"""Fit an offline mask verifier on native training proposals and filter only additions."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F
from ultralytics import YOLO

from export_parcel_video import studio_instances
from parcel_baggage_check import crop, features
from reflected_parcels import SIDE, unpack


def extract(model, dataset, predictions, baseline=None):
    names = json.loads((dataset/'names.json').read_text())
    frames = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), SIDE, SIDE, 3)
    counts, patches, encoded = [], [], []
    def flush():
        if patches:
            encoded.append(features(model, patches).reshape(len(patches)//2, -1))
            patches.clear()

    with predictions.open() as inp:
        for i, (name, line) in enumerate(zip(names, inp, strict=True)):
            pred = json.loads(line)
            owners = unpack(pred, 'original')
            start = 0 if baseline is None else len(baseline[i]['runs'])
            if baseline is not None:
                if baseline[i]['image'] != name or studio_instances(pred)[1][:start] != baseline[i]['runs']:
                    raise ValueError('Native mask prefix mismatch')
            counts.append(len(pred['objects']) - start)
            for j in range(start, len(pred['objects'])):
                mask = owners == j+1
                y, x = np.nonzero(mask)
                if not x.size:
                    raise ValueError('Empty training or supplementary instance')
                box = x.min(), y.min(), x.max()+1, y.max()+1
                rgb = frames[i]
                patches.append(crop(Image.fromarray(rgb), box))
                masked = np.where(mask[:, :, None], rgb, np.uint8(114))
                patches.append(crop(Image.fromarray(masked), box))
                if len(patches) == 32:
                    flush()
    flush()
    return counts, torch.cat(encoded) if encoded else None


def train(model, args):
    names = json.loads((args.dataset/'names.json').read_text())
    if not all(name.startswith('images/train/') for name in names):
        raise ValueError('Expected training images')
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with args.predictions.open() as inp, (tmp/'runs').open('w') as dest:
            for name, line in zip(names, inp, strict=True):
                runs = studio_instances(json.loads(line))[1]
                print(json.dumps(dict(image=name, runs=runs)), file=dest)
        scorer = Path(__file__).resolve().parents[1]/'belts/full-frame-mask-score.cjs'
        subprocess.run(['node', scorer, args.dataset, tmp/'runs', tmp/'scores'], check=True, stdout=subprocess.DEVNULL)
        scores = json.loads((tmp/'scores').read_text())['frames']
    counts, x = extract(model, args.dataset, args.predictions)
    y = torch.tensor([float(iou >= .5) for row in scores for iou in row['mask']])
    if counts != [len(row['mask']) for row in scores] or len(torch.unique(y)) != 2:
        raise ValueError('Invalid training targets')
    x = x.clone()
    w = torch.zeros(x.shape[1], requires_grad=True)
    b = torch.zeros((), requires_grad=True)
    opt = torch.optim.LBFGS([w,b], max_iter=100, line_search_fn='strong_wolfe')

    def closure():
        opt.zero_grad()
        loss = F.binary_cross_entropy_with_logits(x @ w + b,y) + .0001 * w.square().sum()
        loss.backward()
        return loss

    opt.step(closure)
    torch.save(dict(w=w.detach(), b=b.detach()), args.head)
    print(f'{len(names)} images, {int(y.sum())} matched and {int((1-y).sum())} unmatched training masks')


def apply(model, args):
    base = [json.loads(row) for row in args.baseline.read_text().splitlines()]
    names = json.loads((args.dataset/'names.json').read_text())
    if [row['image'] for row in base] != names:
        raise ValueError('Baseline and dataset differ')
    counts, x = extract(model, args.dataset, args.predictions, base)
    head = torch.load(args.head, map_location='cpu', weights_only=True)
    scores = (x @ head['w'] + head['b']).sigmoid() if x is not None else []
    offset = 0
    with args.predictions.open() as inp, args.output.open('x') as out:
        for row, n, line in zip(base, counts, inp, strict=True):
            original = row['runs']
            extra = studio_instances(json.loads(line))[1][len(original):]
            kept = [r for r,s in zip(extra,scores[offset:offset+n],strict=True) if s >= args.threshold]
            print(json.dumps(dict(image=row['image'],runs=original+kept),separators=(',',':')),file=out)
            offset += n


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('backbone','head','dataset','predictions'):
        parser.add_argument(key, type=Path)
    sub = parser.add_subparsers(dest='command',required=True)
    sub.add_parser('fit')
    check = sub.add_parser('apply')
    check.add_argument('baseline',type=Path)
    check.add_argument('output',type=Path)
    check.add_argument('--threshold',type=float,choices=(.5,.9),default=.9)
    args = parser.parse_args()
    digest = hashlib.sha256(args.backbone.read_bytes()).hexdigest()
    if digest != '55ed65c56c91713d23e8402371c6c49a6fd84f257f7dce452e8d70e41dcbe152':
        parser.error('Expected the pinned YOLO11n segmentation backbone')
    torch.set_num_threads(3)
    net = YOLO(str(args.backbone)).model.cpu().eval()
    (train if args.command=='fit' else apply)(net,args)
