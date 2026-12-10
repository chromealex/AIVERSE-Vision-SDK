from car_net import CarNet
from vehicle_features import cars,preprocess
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.special import softmax
import json,itertools
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
net=CarNet()
seen=set()
def infer(split):
    scores=[];labels=[]
    with ThreadPoolExecutor(6) as pool:
        for i in range(3):
            rows=cars(split+str(i)+'.parquet')
            while block:=list(itertools.islice(rows,48)):
                images=[]
                for (im,sha),(_,label) in zip(pool.map(preprocess,[b[0] for b in block]),block):
                    if sha not in seen:
                        seen.add(sha);images.append(im);labels.append(label)
                if images:scores.append(net.logits(images))
            print(split,i,len(labels),flush=True)
    np.savez(split+'-resnet.npz',logits=np.vstack(scores),y=labels)
    return np.vstack(scores),np.array(labels)
train,y=infer('train')
counts=np.zeros((196,196),int)
np.add.at(counts,(train.argmax(1),y),1)
_,perm=linear_sum_assignment(-counts)
print('train mapping',counts[np.arange(196),perm].min(),(perm[train.argmax(1)]==y).mean(),flush=True)
np.save('mapping.npy',perm)
z,t=infer('test')
p=softmax(z,axis=1)
ok=perm[z.argmax(1)]==t
keep=p.max(1)>=.77
metrics=dict(total=len(t),correct=int(ok.sum()),top1=float(ok.mean()),top5=float((perm[z.argsort(1)[:,-5:]]==t[:,None]).any(1).mean()),accepted=int(keep.sum()),correct_accepted=int(ok[keep].sum()),threshold=.77)
print(metrics)
Path('resnet-metrics.json').write_text(json.dumps(metrics,indent=2))
names=json.loads(Path('train.meta').read_text())['cardData']['dataset_info']['features'][1]['dtype']['class_label']['names']
Path('car-names.json').write_text(json.dumps([names[str(i)] for i in perm],indent=2))
