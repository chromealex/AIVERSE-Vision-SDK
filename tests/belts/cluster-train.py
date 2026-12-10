"""Fit parcel centers and extents using Package-Seg train and empty belt controls."""
import sys, zipfile, time
from pathlib import Path
import numpy as np
import torch
from torch import nn

archive, raw, out = map(Path, sys.argv[1:])
torch.manual_seed(511)
torch.set_num_threads(6)
device = 'mps' if torch.backends.mps.is_available() else 'cpu'
print(device)
def pixels(path):
    x = torch.from_numpy(np.fromfile(path, np.uint8).reshape(-1,152,2,152,2,3))
    return (x.float().mean((2,4)).permute(0,3,1,2).contiguous()-128)/96

def load(split):
    x = pixels(raw / (split+'.rgb'))
    t = torch.zeros(len(x),5,19,19)
    with zipfile.ZipFile(archive) as z:
        names = sorted(n for n in z.namelist() if n.startswith('images/'+split+'/') and n.endswith('.jpg'))
        assert len(names)==len(x)
        for i,name in enumerate(names):
            for line in z.read(name.replace('images/', 'labels/')[:-3]+'txt').splitlines():
                p = np.array(line.split()[1:],float).reshape(-1,2)*19
                lo,hi = p.min(0),p.max(0)
                cx,cy = (lo+hi)/2
                w,h = hi-lo
                if min(w,h)<.25: continue
                a,b = int(cx),int(cy)
                t[i,:,b,a] = torch.tensor([1,cx-a-.5,cy-b-.5,np.log(w/3),np.log(h/3)])
    if split=='train':
        neg = pixels(out/'neg.rgb')
        x = torch.cat((x,neg))
        t = torch.cat((t,torch.zeros(len(neg),5,19,19)))
    return x.to(device), t.to(device)

x,t = load('train')
v,u = load('val')
layers=[]
c=3
for width,stride in [(8,2),(12,2),(16,2),(24,1),(24,1),(24,1)]:
    layers.extend([nn.Conv2d(c,width,3,stride,1,bias=False),nn.BatchNorm2d(width),nn.ReLU()])
    c=width
model=nn.Sequential(*layers,nn.Conv2d(c,5,1)).to(device)
model[-1].bias.data[0]=-3
opt=torch.optim.AdamW(model.parameters(),lr=.004)
schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,40,eta_min=.0003)
def loss(y,target):
    mask=target[:,0]
    prob=y[:,0].contiguous().sigmoid()
    cls=nn.functional.binary_cross_entropy_with_logits(y[:,0].contiguous(),mask,reduction='none')
    return ((cls*(mask-prob).square()).sum()+((y[:,1:]-target[:,1:]).abs().sum(1)*mask).sum()*.8)/mask.sum().clamp(min=1)
start=time.time()
best=1e9
for epoch in range(40):
    model.train()
    for idx in torch.randperm(len(x)).split(48):
        a,b=x[idx],t[idx]
        if torch.rand(())<.5:
            a,b=a.flip(3),b.flip(3)
            b[:,1]*=-1
        a=a*(.8+.4*torch.rand(len(a),1,1,1,device=device))+.25*(torch.rand(len(a),1,1,1,device=device)-.5)
        opt.zero_grad()
        error=loss(model(a),b)
        error.backward()
        opt.step()
    schedule.step()
    model.eval()
    with torch.no_grad():
        pred=torch.cat([model(f) for f in v.split(48)])
        score=loss(pred,u).item()
        print(epoch,round(time.time()-start,1),round(score,4),int((pred[:,0]>0).sum()),int(u[:,0].sum()))
        if score<best:
            best=score
            torch.save(model,out/'cluster.pt')
            model.to(device)
