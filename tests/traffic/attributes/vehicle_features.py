"""Frozen ImageNet features for one cropped vehicle per image."""
import io
import hashlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
import torch
from torchvision.models import EfficientNet_B0_Weights, efficientnet_b0

class Encoder:
    def __init__(self):
        self.device = 'mps' if torch.backends.mps.is_available() else 'cpu'
        torch.set_num_threads(4)
        self.model = efficientnet_b0(weights=EfficientNet_B0_Weights.IMAGENET1K_V1, progress=False)
        self.model.classifier = torch.nn.Identity()
        self.model.eval().to(self.device)

    @torch.inference_mode()
    def encode(self, images):
        x = torch.from_numpy(np.stack(images)).permute(0, 3, 1, 2).float().div_(255)
        x = (x - torch.tensor([.485,.456,.406])[None,:,None,None]) / torch.tensor([.229,.224,.225])[None,:,None,None]
        return self.model(x.to(self.device)).cpu().numpy()

def preprocess(raw):
    with Image.open(io.BytesIO(raw)) as im:
        im = ImageOps.exif_transpose(im).convert('RGB')
        x = np.asarray(im.resize((224,224), Image.Resampling.BILINEAR))
    return x, hashlib.sha256(x.tobytes()).hexdigest()

def color_features(x):
    parts = []
    for patch in (x[28:196,28:196],x[80:180,50:174]):
        hsv = np.asarray(Image.fromarray(patch).convert('HSV'))
        for i in range(3):
            parts.extend(np.bincount(hsv[:,:,i].ravel()//16, minlength=16)/hsv[:,:,i].size)
        for channel in patch.transpose(2,0,1):
            parts.extend(np.quantile(channel,[.1,.3,.5,.7,.9])/255.)
    return np.array(parts,dtype='float32')

def cache(enc, rows, out, color=False):
    from concurrent.futures import ThreadPoolExecutor
    import itertools
    stream = iter(rows)
    features, labels, hashes = [], [], []
    with ThreadPoolExecutor(5) as pool:
        while batch := list(itertools.islice(stream,48)):
            prepared = list(pool.map(preprocess,[b[0] for b in batch]))
            x,h = zip(*prepared)
            desc = enc.encode(x)
            if color:
                desc = np.column_stack([desc,np.stack(list(pool.map(color_features,x)))])
            features.append(desc)
            hashes.extend(h)
            labels.extend(b[1] for b in batch)
            if len(labels)%480==0:print(out,len(labels),flush=True)
    np.savez(out,x=np.vstack(features),y=labels,sha=hashes)
    print(out,len(labels),'done',flush=True)

def cars(file):
    import pyarrow.parquet as pq
    for b in pq.ParquetFile(file).iter_batches(96,columns=['image','label']):
        for item in b.to_pylist():
            yield item['image']['bytes'],item['label']

if __name__=='__main__':
    import sys
    enc=Encoder()
    for arg in sys.argv[1:]:
        f=Path(arg)
        if f.is_dir():
            pics=sorted(p for p in f.glob('*/*') if p.suffix.lower() in ('.jpg','.jpeg','.png'))
            cache(enc,((p.read_bytes(),p.parent.name) for p in pics),'colors.npz',True)
        else:
            cache(enc,cars(f),f.stem+'.npz')
