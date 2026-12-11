"""Fit a small supplemental centre detector to offline sorting proposals."""
import io,json,sys,time,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F
from train_dense_parcels import target,training_names

def samples(folder, archive):
    images=np.fromfile(folder/'train.rgb',np.uint8).reshape(-1,304,304,3)
    boxes=json.loads((folder/'pseudo.json').read_text())
    if len(images)!=405 or len(boxes)!=405:
        raise ValueError('Expected 405 sorting frames and label lists')
    refs=[]
    for row in boxes:
        refs.append(target([f'0 {x/304} {y/304} {(x+w)/304} {(y+h)/304}' for x,y,w,h in row]))
    # Train this *specialist* to abstain on unrelated packaging.
    neg=[]
    with zipfile.ZipFile(archive) as z:
        names,_=training_names(z.namelist())
        for name in names[::5]:
            with Image.open(io.BytesIO(z.read(name))) as im:
                neg.append(np.asarray(im.convert('RGB').resize((304,304),Image.Resampling.BILINEAR)))
    x=torch.from_numpy(np.concatenate([images,neg])).permute(0,3,1,2).contiguous()
    t=torch.from_numpy(np.concatenate([refs,np.zeros((len(neg),5,28,28),np.float32)]))
    return x,t

def train(folder,archive):
    torch.manual_seed(730)
    torch.set_num_threads(5)
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    x,t=samples(folder,archive)
    x=F.interpolate(x.float(),size=(224,224),mode='bilinear',align_corners=False).to(device)
    t=t.to(device)
    layers=[]
    channels=3
    for width,stride in [(8,2),(16,2),(24,2),(32,1),(32,1),(24,1)]:
        layers.extend([nn.Conv2d(channels,width,3,stride,1,bias=False),nn.BatchNorm2d(width),nn.ReLU()])
        channels=width
    net=nn.Sequential(*layers,nn.Conv2d(channels,5,1)).to(device)
    net[-1].bias.data[0]=-3
    opt=torch.optim.AdamW(net.parameters(),lr=.004)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,60,eta_min=.0002)
    ids=torch.cat((torch.arange(len(x)),torch.arange(405)))
    start=time.monotonic()
    for epoch in range(60):
        net.train()
        for idx in ids[torch.randperm(len(ids))].split(48):
            inp=(x[idx]-128)/96
            truth=t[idx]
            for axis in (2,3):
                if torch.rand(())<.5:
                    inp=inp.flip(axis)
                    truth=truth.flip(axis)
                    truth[:,4-axis]*=-1
            shape=(len(idx),1,1,1)
            inp=inp*(.85+.30*torch.rand(shape,device=device))+.25*(torch.rand(shape,device=device)-.5)
            inp=inp+.08*(torch.rand((len(idx),3,1,1),device=device)-.5)
            y=net(inp)
            q=truth[:,0].contiguous()
            logits=y[:,0].contiguous()
            cls=F.binary_cross_entropy_with_logits(logits,q,reduction='none')
            reg=F.smooth_l1_loss(y[:,1:].contiguous(),truth[:,1:].contiguous(),beta=.15,reduction='none').sum(1)
            loss=(cls*(logits.sigmoid()-q).square()+.55*reg*q).sum()/q.sum().clamp(min=1)
            opt.zero_grad()
            loss.backward()
            opt.step()
        schedule.step()
        if (epoch+1)%5==0:
            print(epoch+1,round(time.monotonic()-start,1),round(loss.item(),5),flush=True)
            if (epoch+1)%15==0:
                torch.save(net.eval(),folder/f'sorting-{epoch+1}.pt')
if __name__=='__main__':
    train(Path(sys.argv[1]),Path(sys.argv[2]))
