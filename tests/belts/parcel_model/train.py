from head import torch, np, F, parcel_head
from pathlib import Path
import sys,time,zipfile
archive,root,neg=map(Path,sys.argv[1:4])
fine='--fine' in sys.argv
grid=48 if fine else 32
torch.manual_seed(519 if fine else 518)
torch.set_num_threads(5)
device='mps' if torch.backends.mps.is_available() else 'cpu'
def load(split):
    x=np.memmap(root/(('fine-' if fine else '')+'vision-dense-'+split+'.f16'),np.float16,mode='c').reshape(-1,768,grid,grid)
    y=np.zeros((len(x),5,grid,grid),np.float32)
    with zipfile.ZipFile(archive) as z:
        names=sorted(n for n in z.namelist() if n.startswith('images/'+split+'/') and n.endswith('.jpg'))
        assert len(names)==len(x)
        for i,name in enumerate(names):
            for line in z.read(name.replace('images/','labels/')[:-3]+'txt').splitlines():
                p=np.array(line.split()[1:],float).reshape(-1,2)*grid
                l,t=p.min(0);r,b=p.max(0);w,h=r-l,b-t
                if min(w,h)<.5:continue
                cx,cy=(l+r)/2,(t+b)/2
                for j in range(max(0,int(cy)-1),min(grid,int(cy)+2)):
                    for k in range(max(0,int(cx)-1),min(grid,int(cx)+2)):
                        u,v=cx-k-.5,cy-j-.5
                        if abs(u)>max(.5,w*.45) or abs(v)>max(.5,h*.45):continue
                        q=np.exp(-.6*(u*u+v*v))
                        if q>y[i,0,j,k]:y[i,:,j,k]=[q,u,v,np.log(w/6),np.log(h/8)]
    if split=='train':
        n=np.memmap(neg,np.float16,mode='c').reshape(-1,768,grid,grid)[::3]
        x=np.concatenate([x,n]);y=np.concatenate([y,np.zeros((len(n),5,grid,grid),np.float32)])
    return torch.from_numpy(x).to(device),torch.from_numpy(y).to(device)
def criterion(p,t):
    q=t[:,0]
    a=p[:,0].contiguous()
    cls=F.binary_cross_entropy_with_logits(a,q,reduction='none')*(a.sigmoid()-q).square()
    reg=F.smooth_l1_loss(p[:,1:].contiguous(),t[:,1:].contiguous(),reduction='none',beta=.25).sum(1)
    return (cls.sum()+.65*(reg*q).sum())/q.sum().clamp(min=1)
print(device)
x,t=load('train');v,g=load('val')
pool=torch.arange(len(x))
if fine:
    # Only the fine head adds the count_wugu group to its training data.
    with zipfile.ZipFile(archive) as z:
        names=sorted(n for n in z.namelist() if n.startswith('images/val/') and n.endswith('.jpg'))
    dense=[j for j,n in enumerate(names) if '_count_wugu_' in n]
    hold=[j for j,n in enumerate(names) if '_wugu20230215_' in n]
    assert len(dense)==120 and len(hold)==147 and not set(dense).intersection(hold)
    nt=len(x)
    x=torch.cat([x,v[dense]]);t=torch.cat([t,g[dense]])
    v=v[hold];g=g[hold]
    pool=torch.cat([torch.arange(nt),torch.arange(nt,len(x)).repeat(3)])
m=parcel_head().to(device)
m[-1].bias.data[0]=-3
opt=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=.01)
epochs=16 if fine else 32
sched=torch.optim.lr_scheduler.OneCycleLR(opt,.003,epochs=epochs,steps_per_epoch=(len(pool)+31)//32,pct_start=.1)
best=100
start=time.time()
for ep in range(epochs):
    m.train()
    for ids in pool[torch.randperm(len(pool))].split(32):
        a=x[ids].float();b=t[ids]
        if torch.rand(())<.5:
            a,b=a.flip(3),b.flip(3)
            b[:,1]*=-1
        if torch.rand(())<.5:
            a,b=a.flip(2),b.flip(2)
            b[:,2]*=-1
        if fine:
            dx,dy=torch.randint(-3,4,(2,)).tolist()
            if dx or dy:
                a=F.pad(a,(3,3,3,3),mode="replicate")[:,:,3+dx:3+dx+grid,3+dy:3+dy+grid]
                b=F.pad(b,(3,3,3,3))[:,:,3+dx:3+dx+grid,3+dy:3+dy+grid]
        opt.zero_grad(set_to_none=True)
        loss=criterion(m(a.contiguous()).contiguous(),b.contiguous())
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(),10)
        opt.step();sched.step()
    m.eval()
    with torch.no_grad():
        pred=torch.cat([m(u.float()) for u in v.split(32)])
        score=criterion(pred,g).item()
        peaks=pred[:,0:1].sigmoid()
        n=((peaks==F.max_pool2d(peaks,3,1,1))&(peaks>.35)).sum().item()
        print(ep,round(time.time()-start,1),round(score,4),int(n))
        if score<best:
            best=score
            torch.save({k:u.cpu() for k,u in m.state_dict().items()},'best.tmp')
            Path('best.tmp').replace('large.pt' if fine else 'head.pt')
            np.save('largeval.npy' if fine else 'headval.npy',pred.cpu().numpy())
