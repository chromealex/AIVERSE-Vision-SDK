"""Fit a local carton verifier to proposals from the frozen Studio model."""
import base64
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
from train_dense_parcels import training_names


def detector(*, printed=False):
    text = (Path(__file__).resolve().parents[2]/'warehouse/dense-parcel-weights.js').read_text()
    name = 'sortingLayers' if printed else 'denseParcelLayers'
    layers = json.JSONDecoder().raw_decode(text.split('const '+name+'=')[1])[0]
    net = []
    for stride, size, channels, block in layers:
        data = base64.b64decode(block)
        params = np.frombuffer(data, '<f4', 2*channels).reshape(2, channels)
        w = np.frombuffer(data, 'i1', offset=8*channels).reshape(channels,-1,size,size)
        conv = nn.Conv2d(w.shape[1], channels, size, stride, size//2)
        conv.weight.data.copy_(torch.from_numpy(w*params[0,:,None,None,None]))
        conv.bias.data.copy_(torch.tensor(params[1]))
        net.append(conv)
        if size != 1:
            net.append(nn.ReLU())
    return nn.Sequential(*net).eval()


def proposals(pred):
    size = pred.shape[-1]
    y,x = np.nonzero(pred[0]>=-1.6)
    score,dx,dy,lw,lh = pred[:,y,x]
    unit = 304/size
    cx,cy = (x+.5+dx)*unit,(y+.5+dy)*unit
    w,h = 1.5*unit*np.exp(lw),2.5*unit*np.exp(lh)
    boxes = np.stack((cx-w,cy-h,cx+w,cy+h),1).round().clip(0,304)
    keep = []
    for i in np.argsort(-score):
        b = boxes[i]
        if min(b[2:]-b[:2])<5:
            continue
        if keep and overlap(np.array(keep), b).max()>.4:
            continue
        keep.append(b)
    return keep


def overlap(boxes,b):
    common = np.maximum(0,np.minimum(boxes[:,2:],b[2:])-np.maximum(boxes[:,:2],b[:2])).prod(1)
    return common/((boxes[:,2:]-boxes[:,:2]).prod(1)+(b[2:]-b[:2]).prod()-common)


def crop(rgb,b):
    x,y = b[:2]
    w,h = b[2:]-b[:2]
    p = (np.arange(32)+.5)/20-.3
    return rgb[np.floor(y+p*h).astype(int).clip(0,303)[:,None],
               np.floor(x+p*w).astype(int).clip(0,303)]


def samples(archive, device):
    net = detector().to(device)
    patches,labels = [],[]
    with zipfile.ZipFile(archive) as z, torch.no_grad():
        train,dense = training_names(z.namelist())
        names = train+dense
        for start in range(0,len(names),24):
            images,refs = [],[]
            for name in names[start:start+24]:
                with Image.open(io.BytesIO(z.read(name))) as im:
                    images.append(np.asarray(im.convert('RGB').resize((304,304),Image.Resampling.BICUBIC)))
                targets = []
                for line in z.read(name.replace('images/', 'labels/')[:-3]+'txt').splitlines():
                    pts = np.array(line.split()[1:],float).reshape(-1,2)*304
                    targets.append(np.r_[pts.min(0),pts.max(0)])
                refs.append(np.array(targets).reshape(-1,4))
            x = torch.from_numpy(np.stack(images)).permute(0,3,1,2).float().to(device)
            for size in (224,296):
                out = net((F.interpolate(x,(size,size),mode='bilinear',align_corners=False)-128)/96)
                for im,ref,pred in zip(images,refs,out.cpu().numpy()):
                    for b in proposals(pred):
                        iou = overlap(ref,b).max(initial=0)
                        patches.append(crop(im,b))
                        labels.append(iou>=.5)
            if start%240==0:
                print(start,len(patches),sum(labels),flush=True)
    return torch.from_numpy(np.stack(patches)).permute(0,3,1,2).contiguous(),torch.tensor(labels,dtype=torch.float32)


def train(archive,folder):
    torch.manual_seed(721)
    torch.set_num_threads(5)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    x,y = samples(archive,device)
    print(device,len(y),int(y.sum()),flush=True)
    x,y = x.to(device),y.to(device)
    layers = []
    channels = 3
    for width,stride in [(12,2),(24,2),(32,2),(48,1),(32,1)]:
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
            mean = inp.mean((2,3),keepdim=True)
            std = (inp-mean).square().mean((2,3),keepdim=True).clamp(min=576).sqrt()
            inp = (inp-mean)/std
            inp = inp*(.8+.4*torch.rand((len(idx),3,1,1),device=device))
            logits = net(inp).mean((1,2,3))
            loss = F.binary_cross_entropy_with_logits(logits,y[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
        schedule.step()
        print(epoch+1,loss.item(),flush=True)
        if (epoch+1)%8==0:
            torch.save(net.eval(),folder/f'patch-{epoch+1}.pt')


if __name__=='__main__':
    train(Path(sys.argv[1]),Path(sys.argv[2]))
