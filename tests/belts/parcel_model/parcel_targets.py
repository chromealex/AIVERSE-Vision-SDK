"""Shared parcel training targets for the original archive and Studio corrections."""
from head import np, F


def add_polygon(target, points):
    grid=target.shape[-1]
    p=np.asarray(points,dtype=float)*grid
    l,t=p.min(0);r,b=p.max(0);w,h=r-l,b-t
    if min(w,h)<.5:return
    cx,cy=(l+r)/2,(t+b)/2
    for j in range(max(0,int(cy)-1),min(grid,int(cy)+2)):
        for k in range(max(0,int(cx)-1),min(grid,int(cx)+2)):
            u,v=cx-k-.5,cy-j-.5
            if abs(u)>max(.5,w*.45) or abs(v)>max(.5,h*.45):continue
            q=np.exp(-.6*(u*u+v*v))
            if q>target[0,j,k]:target[:,j,k]=[q,u,v,np.log(w/6),np.log(h/8)]


def criterion(p,t):
    q=t[:,0]
    a=p[:,0].contiguous()
    cls=F.binary_cross_entropy_with_logits(a,q,reduction='none')*(a.sigmoid()-q).square()
    reg=F.smooth_l1_loss(p[:,1:].contiguous(),t[:,1:].contiguous(),reduction='none',beta=.25).sum(1)
    return (cls.sum()+.65*(reg*q).sum())/q.sum().clamp(min=1)
