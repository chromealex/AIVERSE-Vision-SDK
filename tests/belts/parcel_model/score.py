import numpy as np,json,sys
from scipy.ndimage import maximum_filter
from pathlib import Path
def candidates(pred,conf=.25,nms=.45):
    stride=304/pred.shape[-1]
    p=1/(1+np.exp(-pred[0].clip(-30,30)))
    yy,xx=np.where((p>=conf)&(p==maximum_filter(p,size=3)))
    if not len(xx):return []
    u,v,lw,lh=pred[1:,yy,xx]
    cx=(xx+.5+u)*stride;cy=(yy+.5+v)*stride
    dx=3*stride*np.exp(lw.clip(-5,3));dy=4*stride*np.exp(lh.clip(-5,3))
    r=np.rint(np.stack([cx-dx,cy-dy,cx+dx,cy+dy],axis=1).clip(0,304)).astype(int)
    out=[]
    for j in np.argsort(-p[yy,xx]):
        x,y,a,b=map(int,r[j]);w=a-x;h=b-y
        if w<4 or h<4:continue
        for (l,t,rw,rh),_ in out:
            ov=max(0,min(a,l+rw)-max(l,x))*max(0,min(b,t+rh)-max(t,y))
            if ov>nms*(w*h+rw*rh-ov):break
        else:out.append(([x,y,w,h],float(p[yy[j],xx[j]])))
    return out


def decode(pred,conf=.25,nms=.45):
    return [box for box,_ in candidates(pred,conf,nms)]


def measure(pred,root,conf,out=None,decoder=decode):
    labels=json.loads((root/'test.json').read_text())
    names=json.loads((root/'names.json').read_text())
    assert len(labels)==len(names)==len(pred)
    rows=[]
    for f,truth,z in zip(names,labels,pred):
        boxes=decoder(z,conf)
        pairs=[]
        for i,(x,y,w,h) in enumerate(boxes):
            for j,(l,t,rw,rh) in enumerate(truth):
                ov=max(0,min(x+w,l+rw)-max(l,x))*max(0,min(y+h,t+rh)-max(t,y))
                if ov>0:
                    q=ov/(w*h+rw*rh-ov)
                    if q>=.5:pairs.append((q,i,j))
        used=set();hit=set()
        for q,i,j in sorted(pairs,reverse=True):
            if i not in used and j not in hit:used.add(i);hit.add(j)
        rows.append(dict(image=f,expected=len(truth),predicted=len(boxes),matched=len(hit),
            boxes=[b+[i in used] for i,b in enumerate(boxes)],detected=[j in hit for j in range(len(truth))]))
    a,b,c=[sum(r[k] for r in rows) for k in ('expected','predicted','matched')]
    summary=dict(expected=a,predicted=b,matched=c,precision=c/max(1,b),recall=c/a if a else None,
        exact=sum(r['predicted']==r['expected'] for r in rows),missedEntirely=sum(r['expected']>0 and not r['predicted'] for r in rows))
    if out:Path(out).write_text(json.dumps(dict(summary=summary,frames=rows)))
    print(conf,c,b-c,round(c/max(1,b),3),round(c/a,3) if a else None,summary['exact'])
if __name__=='__main__':
    pred=np.load(sys.argv[1])
    root=Path(sys.argv[2])
    if len(sys.argv)>3:measure(pred,root,float(sys.argv[3]),sys.argv[4])
    else:
        for t in [.15,.2,.25,.3,.35,.4,.45,.5,.55,.6,.65,.7,.75,.8]:
            measure(pred,root,t)
