"""Build local parcel training crops from the fine feature files."""
import argparse
import zipfile
import numpy as np
import torch
from refiner import patches
from pathlib import Path
from head import parcel_head
from score import candidates
from dual import overlap


def dataset(root, name):
    x=np.memmap(root/('fine-'+name+'.f16'),np.float16,mode='c').reshape(-1,768,48,48)
    return torch.from_numpy(x)
def labels(archive, split):
    with zipfile.ZipFile(archive) as z:
        names=sorted(n for n in z.namelist() if n.startswith('images/'+split+'/') and n.endswith('.jpg'))
        res=[]
        for n in names:
            r=[]
            for line in z.read(n.replace('images/','labels/')[:-3]+'txt').splitlines():
                p=np.array(line.split()[1:],float).reshape(-1,2)*304
                l,t=p.min(0);w,h=p.max(0)-p.min(0)
                if min(w,h)>=4:r.append([l,t,w,h])
            res.append(r)
        return names,res
def create(rng,truth,pred):
    boxes=[r for r,p in candidates(pred,.13)]
    for x,y,w,h in truth:
        for sigma in [.04,.15,.28,.45]:
            if min(w,h)<7:continue
            u,v,a,b=rng.normal(size=4)*sigma
            rw,rh=w*np.exp(a),h*np.exp(b)
            l,t=x+w*(.5+u)-rw*.5,y+h*(.5+v)-rh*.5
            l,t,r,d=np.clip([l,t,l+rw,t+rh],0,304)
            if min(r-l,d-t)>=4:boxes.append([l,t,r-l,d-t])
    examples=[]
    for box in boxes:
        x,y,w,h=box
        score,ref=max(((overlap(box,r),r) for r in truth),default=(0.,box),key=lambda p:p[0])
        l,t,rw,rh=ref
        examples.append((box,[score,(l+rw/2-x-w/2)/w,(t+rh/2-y-h/2)/h,np.log(rw/w),np.log(rh/h)]))
    return examples
if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('archive', 'features', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    archive = args.archive
    args.output.mkdir()
    torch.set_num_threads(5)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    rng=np.random.default_rng(520)
    model=parcel_head()
    model.load_state_dict(torch.load(Path(__file__).with_name('large.pt'),weights_only=True,map_location='cpu'))
    model=model.to(device).eval()
    with torch.inference_mode():
        for split in ['val','train','neg']:
            data=dataset(args.features, 'vision-dense-'+split if split!='neg' else 'vision511-neg')
            if split!='neg':names,truth=labels(archive, split)
            else:names,truth=['neg']*len(data),[[]]*len(data)
            if len(names) != len(data): raise ValueError("Feature count does not match archive")
            # Save in bounded-size batches for training.
            for start in range(0,len(data),32):
                feats=data[start:start+32].to(device).float()
                pr=model(feats).cpu().numpy()
                rows=[];ids=[]
                for j,p in enumerate(pr):
                    if split=='val' and '_count_wugu_' not in names[start+j]:continue
                    examples=create(rng,truth[start+j],p)
                    rows.extend(examples);ids.extend([j]*len(examples))
                if not rows:continue
                xx,yy=zip(*rows)
                sampled=patches(feats,xx,ids)
                path=args.output/(split+str(start)+'.pt')
                torch.save((sampled.half().cpu(),torch.tensor(np.array(yy),dtype=torch.float32)),path)
                print(split,start,len(rows))
