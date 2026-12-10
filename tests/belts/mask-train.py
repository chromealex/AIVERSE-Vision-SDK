"""Fit an instance mask head on Package-Seg training polygons. No test images."""
import sys, zipfile, time, base64, json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn.utils import fuse_conv_bn_eval

archive, raw, output = map(Path, sys.argv[1:])
torch.set_num_threads(5)
torch.manual_seed(514)
rng = np.random.default_rng(514)
size = 24
axis = (np.arange(size)+.5)/size-.5
grid = np.stack(np.meshgrid(axis,axis),axis=-1)

def samples(split):
    images=np.memmap(raw/(split+'.rgb'),dtype=np.uint8,mode='r').reshape(-1,304,304,3)
    examples=[]
    with zipfile.ZipFile(archive) as z:
        names=sorted(n for n in z.namelist() if n.startswith('images/'+split+'/') and n.endswith('.jpg'))
        assert len(names)==len(images)
        for i,name in enumerate(names):
            for line in z.read(name.replace('images/','labels/')[:-3]+'txt').splitlines():
                p=np.array(line.split()[1:],float).reshape(-1,2)*304
                low,high=p.min(0),p.max(0)
                if min(high-low)<4: continue
                center=(low+high)*.5+(high-low)*rng.uniform(-.13,.13,2)
                span=(high-low)*rng.uniform(.83,1.22,2)*1.4
                coords=center+span*grid
                x,y=coords[:,:,0],coords[:,:,1]
                xi,yi=np.clip(coords.astype(int),0,303).transpose(2,0,1)
                rgb=images[i,yi,xi].astype(float)
                rgb=(rgb-rgb.mean((0,1)))/rgb.std((0,1)).clip(min=24)
                # Pixel-center even-odd polygon fill in crop coordinates.
                left,top=p.T
                right,bottom=np.roll(p,1,axis=0).T
                ys=y[:,:1]
                cross=(ys<top)!=(ys<bottom)
                edges=left+(ys-top)*(right-left)/np.where(top==bottom,1,bottom-top)
                edges=np.where(cross,edges,-1e9)
                cut=np.clip(np.ceil((edges-x[0,0])*size/span[0]).astype(int),0,size)
                delta=np.zeros((size,size+1),np.int32)
                np.add.at(delta,(np.arange(size)[:,None],cut),cross.astype(int))
                mask=delta[:,:size].cumsum(1)%2
                examples.append(np.dstack((rgb,np.abs(grid)*2,mask)))
    return torch.tensor(np.asarray(examples,dtype=np.float32)).permute(0,3,1,2).contiguous()

def export():
    layers=[]
    for i in range(0,len(net),3):
        conv=fuse_conv_bn_eval(net[i],net[i+1]) if i+1<len(net) else net[i]
        w=conv.weight.detach().flatten(1)
        scale=w.abs().amax(1).clamp(min=1e-8)/127
        values=(w/scale[:,None]).round().to(torch.int8).numpy().tobytes()
        params=torch.stack([scale,conv.bias.detach()]).numpy().astype('<f4').tobytes()
        layers.append([conv.dilation[0],conv.kernel_size[0],conv.out_channels,base64.b64encode(params+values).decode()])
    output.write_text('// Package-Seg polygon supervision, CC BY 4.0. See README.\nconst parcelMaskLayers='+json.dumps(layers)+';\n')

train=samples('train')
val=samples('val')
print(len(train),len(val))
layers=[]
width=5
for n,d in [(8,1),(10,1),(10,2),(8,3),(6,1)]:
    layers.extend([nn.Conv2d(width,n,3,padding=d,dilation=d,bias=False),nn.BatchNorm2d(n),nn.ReLU()])
    width=n
net=nn.Sequential(*layers,nn.Conv2d(width,1,1))
opt=torch.optim.AdamW(net.parameters(),lr=.005)
schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,14)
best=0
for epoch in range(14):
    net.train()
    for batch in torch.randperm(len(train)).split(96):
        a=train[batch]
        if torch.rand(())<.5:a=a.transpose(2,3).contiguous()
        if torch.rand(())<.5:a=a.flip(2)
        if torch.rand(())<.5:a=a.flip(3)
        opt.zero_grad()
        y=net(a[:,:5])[:,0]
        loss=nn.functional.binary_cross_entropy_with_logits(y,a[:,5])
        loss.backward()
        opt.step()
    schedule.step()
    net.eval()
    with torch.no_grad():
        pred=torch.cat([net(a[:,:5])[:,0] for a in val.split(128)])>0
        ref=val[:,5]>0
        score=((pred&ref).sum((1,2))/(pred|ref).sum((1,2)).clamp(min=1)).float().mean().item()
        print(epoch,round(score,4),flush=True)
        if score>best:
            best=score
            export()
