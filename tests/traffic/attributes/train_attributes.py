"""Fit separate model and paint classifiers. No test threshold selection."""
from pathlib import Path
import json
import numpy as np
import torch
from torch.nn import functional as F

torch.set_num_threads(5)
torch.manual_seed(71)

def load(paths, seen):
    features, labels = [], []
    for path in paths:
        f=np.load(path,allow_pickle=False)
        for x,y,sha in zip(f['x'],f['y'],f['sha']):
            if sha in seen:continue
            seen.add(sha)
            features.append(x)
            labels.append(y)
    return torch.tensor(np.stack(features)),np.asarray(labels)

def split(y, fraction):
    rng=np.random.default_rng(71)
    mask=np.zeros(len(y),bool)
    for cls in np.unique(y):
        ids=rng.permutation(np.flatnonzero(y==cls))
        mask[ids[:max(1,round(len(ids)*fraction))]]=True
    return mask

def fit(key,x,y,tx,ty,names):
    validation=split(y,.16)
    y=torch.as_tensor(y,dtype=torch.long)
    ty=torch.as_tensor(ty,dtype=torch.long)
    fit_x=x[~validation]
    mu=fit_x.mean(0)
    std=fit_x.std(0).clamp(min=.02)
    def norm(a):
        z=((a-mu)/std).clamp(-5,5)
        if key=='color':z[:,1280:]*=3
        return F.normalize(z)
    train,val=norm(fit_x),norm(x[validation])
    target,vy=y[~validation],y[validation]
    clf=torch.nn.Linear(x.size(1),len(names))
    opt=torch.optim.AdamW(clf.parameters(),lr=.045,weight_decay=.025)
    best=float('inf')
    for epoch in range(32):
        for batch in torch.randperm(len(train)).split(384):
            opt.zero_grad()
            loss=F.cross_entropy(clf(train[batch]),target[batch])
            loss.backward()
            opt.step()
        with torch.no_grad():
            score=F.cross_entropy(clf(val),vy).item()
            if score<best:
                best=score
                saved={k:v.detach().clone() for k,v in clf.state_dict().items()}
                best_epoch=epoch+1
    clf.load_state_dict(saved)
    with torch.no_grad():
        logits=clf(val)
        temp=min([.4,.55,.7,.85,1.,1.2,1.5,2.],key=lambda t:F.cross_entropy(logits/t,vy).item())
        p,ids=(logits/temp).softmax(1).max(1)
        threshold=1.
        for limit in np.arange(.5,1.,.01):
            take=p>=limit
            if take.sum()>=40 and (ids[take]==vy[take]).float().mean()>=.90:
                threshold=round(float(limit),2)
                break
        test=clf(norm(tx))/temp
        prob,idx=test.softmax(1).max(1)
        take=prob>=threshold
        ok=idx==ty
        counts=torch.bincount(ty,minlength=len(names))
        per=torch.bincount(ty[ok],minlength=len(names))/counts.clamp(min=1)
        report=dict(task=key,classes=len(names),train=len(target),validation=len(vy),test=len(ty),
            best_epoch=best_epoch,temperature=temp,threshold=threshold,top1=ok.float().mean().item(),
            top5=(test.topk(5).indices==ty[:,None]).any(1).float().mean().item(),
            macro_recall=per[counts>0].mean().item(),accepted=int(take.sum()),
            correct_accepted=int((ok&take).sum()),unknown=int((~take).sum()))
        print(report,flush=True)
        Path(key+'-metrics.json').write_text(json.dumps(report,indent=2)+'\n')
        report['by_class']={name:dict(n=int(n),recall=round(float(r),4)) for name,n,r in zip(names,counts,per)}
        Path(key+'-classes.json').write_text(json.dumps(report,indent=2)+'\n')
        np.savez(key+'-head.npz',mean=mu.numpy(),std=std.numpy(),weight=saved['weight'].numpy(),
                 bias=saved['bias'].numpy(),names=names,temperature=temp,threshold=threshold)

def main(task):
    seen=set()
    if task=='color':
        x,y=load(['colors.npz'],seen)
        names,y=np.unique(y,return_inverse=True)
        hold=split(y,.20)
        fit('color',x[~hold],y[~hold],x[hold],y[hold],names)
    elif task=='model':
        names=json.loads(Path('train.meta').read_text())['cardData']['dataset_info']['features'][1]['dtype']['class_label']['names']
        x,y=load(['train%d.npz'%i for i in range(3)],seen)
        tx,ty=load(['test%d.npz'%i for i in range(3)],seen)
        fit('model',x,y,tx,ty,[names[str(i)] for i in range(len(names))])
    else:raise ValueError(task)

if __name__=='__main__':
    import sys
    for task in sys.argv[1:]:main(task)
