"""Small independent paint classifier. Inputs are RGB vehicle crops."""
from pathlib import Path
import numpy as np
import torch
from torch import nn

def model(n,pretrained=False):
    from torchvision.models import mobilenet_v3_small,MobileNet_V3_Small_Weights
    net=mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.DEFAULT if pretrained else None,progress=False)
    net.classifier=nn.Sequential(nn.Dropout(.25),nn.Linear(576,n))
    return net

if __name__=='__main__':
    import json
    from train_attributes import split
    from vehicle_features import preprocess
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image
    from torch.nn import functional as F
    from copy import deepcopy
    torch.manual_seed(71)
    def read(p):
        im,sha=preprocess(p.read_bytes())
        return np.asarray(Image.fromarray(im).resize((160,160),Image.Resampling.BILINEAR)),sha,p.parent.name
    seen=set();images=[];labels=[]
    with ThreadPoolExecutor(5) as pool:
        for x,h,name in pool.map(read,sorted(p for p in Path('inputs/dataset').glob('*/*') if p.suffix.lower() in ['.png','.jpg','.jpeg'])):
            if h in seen:continue
            seen.add(h);images.append(x);labels.append(name)
    names,y=np.unique(labels,return_inverse=True)
    hold=split(y,.2)
    val=split(y[~hold],.16)
    tr_ids=np.where(~hold)[0][~val];va_ids=np.where(~hold)[0][val];te_ids=np.where(hold)[0]
    dev='mps' if torch.backends.mps.is_available() else 'cpu'
    x=torch.from_numpy(np.stack(images)).permute(0,3,1,2).float().div_(127.5).sub_(1).contiguous().to(dev)
    y=torch.tensor(y,dtype=torch.long,device=dev)
    net=model(len(names),True).to(dev)
    opt=torch.optim.AdamW(net.parameters(),lr=.002)
    epochs=14
    schedule=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=.0014,epochs=epochs,steps_per_epoch=(len(tr_ids)+95)//96)
    best=-1
    @torch.inference_mode()
    def score(ids):
        net.eval()
        return torch.cat([net(x[ix.to(dev)]).cpu() for ix in torch.tensor(ids).split(128)])
    for e in range(epochs):
        net.train()
        for ids in torch.tensor(tr_ids)[torch.randperm(len(tr_ids))].split(96):
            ids=ids.to(dev)
            z=x[ids]
            if torch.rand(1).item()<.5:z=z.flip(3)
            z=F.pad(z,(6,6,6,6),mode='replicate')
            u,v=torch.randint(13,(2,)).tolist();z=z[:,:,u:u+160,v:v+160]
            z=(z+torch.randn(len(ids),1,1,1,device=dev)*.065).clamp(-1,1)
            opt.zero_grad()
            loss=F.cross_entropy(net(z),y[ids],label_smoothing=.035)
            loss.backward();opt.step();schedule.step()
        logits=score(va_ids)
        truth=y.cpu()[va_ids]
        acc=(logits.argmax(1)==truth).float().mean().item()
        print(e+1,round(acc,4),flush=True)
        if acc>best:
            best=acc;best_state=deepcopy(net.state_dict())
    net.load_state_dict(best_state)
    z=score(va_ids)
    temp=min(np.arange(.4,1.51,.05),key=lambda t:F.cross_entropy(z/t,truth).item())
    p,k=(z/temp).softmax(1).max(1)
    threshold=1.
    for t in np.arange(.5,1.,.01):
        kept=p>=t
        if kept.sum()>=40 and (k[kept]==truth[kept]).float().mean()>=.90:
            threshold=round(float(t),2);break
    z=score(te_ids);p,k=(z/temp).softmax(1).max(1)
    ok=k==y.cpu()[te_ids];kept=p>=threshold
    report=dict(classes=names.tolist(),temperature=float(temp),threshold=threshold,test=len(te_ids),
                top1=float(ok.float().mean()),correct=int(ok.sum()),accepted=int(kept.sum()),correct_accepted=int(ok[kept].sum()))
    print(report)
    Path('mobile-metrics.json').write_text(json.dumps(report,indent=2))
    torch.save({k:v.cpu() for k,v in best_state.items()},'mobile.pt')
