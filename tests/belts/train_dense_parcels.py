"""Fit a one-pass 224px parcel detector. No test or development images in training."""
import io
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
import torch
from torch import nn

GRID = 28
SIDE = 224


def training_names(names):
    train = sorted(n for n in names if n.startswith('images/train/') and n.endswith('.jpg'))
    dense = sorted(n for n in names if n.startswith('images/val/') and '_count_wugu_' in n and n.endswith('.jpg'))
    if len(train) != 1638 or len(dense) != 120 or len(set(train + dense)) != 1758:
        raise ValueError('Unexpected Package-Seg training groups')
    return train, dense


def target(lines):
    out = np.zeros((5, GRID, GRID), np.float32)
    for line in lines:
        pts = np.array(line.split()[1:], float).reshape(-1, 2) * GRID
        lo, hi = pts.min(0), pts.max(0)
        x, y = (lo + hi) / 2
        w, h = hi - lo
        if min(w, h) < .3:
            continue
        for j in range(max(0, int(y)-1), min(GRID, int(y)+2)):
            for i in range(max(0, int(x)-1), min(GRID, int(x)+2)):
                dx, dy = x-i-.5, y-j-.5
                q = np.exp(-1.6*(dx*dx + dy*dy))
                if q > max(.12, out[0, j, i]):
                    out[:, j, i] = q, dx, dy, np.log(w/3), np.log(h/5)
    return out


def target_half(row):
    # Map each object's nearest centre cell to a half-size tile, then
    # recompute its soft targets on the new grid rather than shrinking logits.
    lines = []
    for j, i in np.argwhere(row[0] > 0):
        _, dx, dy, lw, lh = row[:, j, i]
        if not (-.5 <= dx < .5 and -.5 <= dy < .5):
            continue
        x, y = i+.5+dx, j+.5+dy
        w, h = 3*np.exp(lw), 5*np.exp(lh)
        points = np.array([x-w/2,y-h/2,x+w/2,y+h/2])/(2*GRID)
        lines.append('0 '+' '.join(str(v) for v in points))
    return target(lines)[:, :GRID//2, :GRID//2]


def sorting_samples(folder):
    # Only the development recording. Check both the frame keys and the
    # annotations against the versioned reference before adding any pixels.
    ref = json.loads(Path(__file__).with_name('sorting-reference.json').read_text())
    keys = ['file-001.mp4#'+k for k in ref['frames']]
    if json.loads((folder/'names.json').read_text()) != keys:
        raise ValueError('Expected the file-001 development frames in reference order')
    w, h = ref['raster']
    raw = (folder/'test.rgb').read_bytes()
    if hashlib.sha256(raw).hexdigest() != '2741b77b61bf8d3bd87c5a5da94cdd6fdad80476389dd62d887a9ab19ee8a31a':
        raise ValueError('Unexpected sorting RGB data. Recreate with sorting-split.py')
    images = np.frombuffer(raw,np.uint8).reshape(len(keys),304,304,3)
    samples, labels = [], []
    for frame,boxes in zip(images,ref['frames'].values()):
        # Move the labelled scene through subcell offsets, keeping edge boxes clipped.
        padded = np.pad(frame, ((6,6),(6,6),(0,0)), mode='edge')
        for dx in (-6,-3,0,3,6):
            for dy in (-6,-3,0,3,6):
                samples.append(padded[6-dy:310-dy,6-dx:310-dx])
                lines = []
                for x,y,a,b in boxes:
                    left, top = max(0,x/w+dx/304), max(0,y/h+dy/304)
                    right, bottom = min(1,(x+a)/w+dx/304), min(1,(y+b)/h+dy/304)
                    if left < right and top < bottom:
                        lines.append(f'0 {left} {top} {right} {bottom}')
                labels.append(target(lines))
    return np.stack(samples), np.stack(labels)


def train(archive, output, sorting=None, epochs=66):
    torch.manual_seed(714)
    torch.set_num_threads(5)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    with zipfile.ZipFile(archive) as z:
        a, b = training_names(z.namelist())
        names = a+b
        images = np.empty((len(names), 304, 304, 3), np.uint8)
        labels = np.empty((len(names), 5, GRID, GRID), np.float32)
        for k, name in enumerate(names):
            with Image.open(io.BytesIO(z.read(name))) as im:
                images[k] = im.convert('RGB').resize((304, 304), Image.Resampling.BICUBIC)
            labels[k] = target(z.read(name.replace('images/', 'labels/')[:-3]+'txt').splitlines())
    if sorting is not None:
        extra, targets = sorting_samples(sorting)
        images = np.concatenate((images,extra))
        labels = np.concatenate((labels,targets))
    def resize(frames, size):
        return nn.functional.interpolate(frames.float(),(size,size),mode='bilinear',align_corners=False).round().byte()
    raw = torch.from_numpy(images).permute(0,3,1,2).contiguous()
    x = torch.cat([resize(batch,SIDE) for batch in raw.split(48)]).to(device)
    small = torch.cat([resize(batch,SIDE//2) for batch in raw.split(48)]).to(device)
    del raw, images
    tiles = torch.from_numpy(np.stack([target_half(r) for r in labels])).to(device)
    t = torch.from_numpy(labels).to(device)
    layers = []
    channels = 3
    for width, stride in [(8,2),(16,2),(24,2),(32,1),(32,1),(32,1),(24,1)]:
        layers += [nn.Conv2d(channels,width,3,stride,1,bias=False),nn.BatchNorm2d(width),nn.ReLU()]
        channels = width
    net = nn.Sequential(*layers,nn.Conv2d(channels,5,1)).to(device)
    net[-1].bias.data[0] = -3
    if sorting is not None:
        # Resume on a trusted local training checkpoint, never on a user upload.
        old = torch.load(output/'dense-66.pt',map_location='cpu',weights_only=False)
        net.load_state_dict(old.state_dict())
        epochs = 30
    opt = torch.optim.AdamW(net.parameters(),lr=.00065 if sorting is not None else .004)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt,epochs,eta_min=.0002)
    ids = torch.cat((torch.arange(len(x)),torch.arange(len(a),len(names)).repeat(4),
                     torch.arange(len(names),len(x))))
    start = time.monotonic()
    print(device,len(a),len(b),flush=True)
    for epoch in range(epochs):
        net.train()
        for idx in ids[torch.randperm(len(ids))].split(48):
            if torch.rand(()) < .35:
                pick = torch.randint(len(a),(len(idx)*4,))
                def mosaic(v):
                    tl,tr,bl,br = v[pick].chunk(4)
                    return torch.cat((torch.cat((tl,tr),3),torch.cat((bl,br),3)),2)
                inp, truth = mosaic(small), mosaic(tiles)
            else:
                inp, truth = x[idx], t[idx]
            inp = (inp.float()-128)/96
            if torch.rand(()) < .5:
                inp,truth = inp.flip(3),truth.flip(3)
                truth[:,1] *= -1
            shape = (len(idx),1,1,1)
            inp = inp*(.8+.4*torch.rand(shape,device=device))+.4*(torch.rand(shape,device=device)-.5)
            y = net(inp)
            q = truth[:,0].contiguous()
            logits = y[:,0].contiguous()
            cls = nn.functional.binary_cross_entropy_with_logits(logits,q,reduction='none')
            reg = nn.functional.smooth_l1_loss(y[:,1:].contiguous(),truth[:,1:].contiguous(),beta=.15,reduction='none').sum(1)
            loss = (cls*(logits.sigmoid()-q).square()+.55*reg*q).sum()/q.sum().clamp(min=1)
            opt.zero_grad()
            loss.backward()
            opt.step()
        schedule.step()
        print(epoch+1,round(time.monotonic()-start,1),round(loss.item(),5),flush=True)
        if (epoch+1)%10 == 0 or epoch+1 == epochs:
            torch.save(net.eval(),output / f'dense-{epoch+1}.pt')


if __name__ == '__main__':
    train(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv)>3 else None)
