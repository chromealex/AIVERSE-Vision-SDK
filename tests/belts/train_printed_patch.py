"""Verify printed parcel candidates with a small network trained on local crops."""
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F
from train_carton_patch import crop, overlap, proposals, detector
from train_dense_parcels import training_names


def samples(archive, folder, device):
    rng = np.random.default_rng(733)
    images = np.memmap(folder/'train.rgb', mode='r', dtype=np.uint8).reshape(-1,304,304,3)
    labels = json.loads((folder/'pseudo.json').read_text())
    if len(images) != 405 or len(labels) != 405:
        raise ValueError('Expected the file-001 training split')
    patches, targets = [], []
    def add(image, box, positive):
        patches.append(crop(image, box))
        targets.append(float(positive))

    for image, row in zip(images, labels, strict=True):
        truth = np.array([[x,y,x+w,y+h] for x,y,w,h in row]).reshape(-1,4)
        for box in truth:
            size = box[2:]-box[:2]
            if min(size)<12 or max(size)>70:
                continue
            add(image, box, True)
            # Teach tolerance to crop errors, and reject shifted background.
            for scale in (.10,.15,.40,.65):
                offset = rng.uniform(-scale,scale,2)*size
                delta = rng.uniform(-.10,.10,2)*size
                other = box + np.r_[offset-delta,offset+delta]
                score = overlap(truth,other).max()
                if score >= .55 or score < .22:
                    add(image,other,score >= .55)
    net = detector().to(device)
    specialist = detector(printed=True).to(device)
    with zipfile.ZipFile(archive) as z, torch.no_grad():
        names,_ = training_names(z.namelist())
        for start in range(0,len(names),24):
            batch = []
            for name in names[start:start+24]:
                with Image.open(io.BytesIO(z.read(name))) as im:
                    batch.append(np.asarray(im.convert('RGB').resize((304,304),Image.Resampling.BILINEAR)))
            x = torch.from_numpy(np.stack(batch)).permute(0,3,1,2).float().to(device)
            inp = (F.interpolate(x,(224,224),mode='bilinear',align_corners=False)-128)/96
            for image, raw, extra in zip(batch,net(inp).cpu().numpy(),specialist(inp).cpu().numpy(),strict=True):
                for box in proposals(raw)[:3] + proposals(extra)[:6]:
                    add(image,box,False)
                origin = rng.integers(0,245,2)
                add(image,np.r_[origin,origin+rng.integers(20,59,2)],False)
    return torch.from_numpy(np.stack(patches)).permute(0,3,1,2).contiguous(),torch.tensor(targets)


def train(archive,folder):
    torch.manual_seed(733)
    torch.set_num_threads(5)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    x,y = samples(archive,folder,device)
    print(device,len(y),int(y.sum()),flush=True)
    x,y = x.to(device),y.to(device)
    layers = []
    channels = 3
    for width,stride in [(8,2),(16,2),(24,2),(24,1)]:
        layers += [nn.Conv2d(channels,width,3,stride,1,bias=False),nn.BatchNorm2d(width),nn.ReLU()]
        channels = width
    net = nn.Sequential(*layers,nn.Conv2d(channels,1,1)).to(device)
    opt = torch.optim.AdamW(net.parameters(),lr=.003)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt,24,eta_min=.0001)
    for epoch in range(24):
        net.train()
        for idx in torch.randperm(len(y)).split(256):
            inp = x[idx].float()
            if torch.rand(())<.5:
                inp = inp.flip(3)
            if torch.rand(())<.5:
                inp = inp.flip(2)
            inp = (inp-128)/96
            inp = inp*(.85+.30*torch.rand((len(idx),1,1,1),device=device))
            inp += .20*(torch.rand((len(idx),1,1,1),device=device)-.5)
            logits = net(inp).mean((1,2,3))
            loss = F.binary_cross_entropy_with_logits(logits,y[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
        schedule.step()
        print(epoch+1,loss.item(),flush=True)
        if (epoch+1)%8==0:
            torch.save(net.eval(),folder/f'verified-patch-{epoch+1}.pt')


if __name__=='__main__':
    train(Path(sys.argv[1]),Path(sys.argv[2]))
