"""Experimental baggage veto for supplementary parcel masks. Uses local checkpoints only."""
import argparse
from contextlib import ExitStack
import io
import json
from pathlib import Path
import random
from zipfile import ZipFile

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F
from ultralytics import YOLO


def crop(image, box):
    left, top, right, bottom = box
    dx, dy = .12 * (right - left), .12 * (bottom - top)
    box = (max(0, int(left-dx)), max(0, int(top-dy)),
           min(image.width, int(np.ceil(right+dx))), min(image.height, int(np.ceil(bottom+dy))))
    return np.asarray(image.crop(box).resize((96, 96), Image.Resampling.BILINEAR))


def suitcase_boxes(archive):
    with ZipFile(archive) as source:
        labels = json.loads(source.read('annotations/instances_val2017.json'))
    suitcase, = [c['id'] for c in labels['categories'] if c['name'] == 'suitcase']
    boxes = {}
    for item in labels['annotations']:
        x, y, w, h = item['bbox']
        if item['category_id'] == suitcase and not item['iscrowd'] and min(w, h) >= 24:
            boxes.setdefault(item['image_id'], []).append((x, y, x+w, y+h))
    return boxes


def training_crops(packages, bags, images):
    patches, classes = [], []
    for image_id, boxes in sorted(suitcase_boxes(bags).items()):
        with Image.open(images / f'{image_id:012}.jpg') as file:
            im = file.convert('RGB')
            patches.extend(crop(im, box) for box in boxes)
            classes.extend([1] * len(boxes))
    negatives = len(patches)
    with ZipFile(packages) as source:
        names = sorted(n for n in source.namelist() if n.startswith('images/train/') and n.endswith('.jpg'))
        random.Random(2612).shuffle(names)
        used = set()
        for name in names:
            group = name.split('.rf.')[0]
            if group in used:
                continue
            with Image.open(io.BytesIO(source.read(name))) as file:
                im = file.convert('RGB')
            for line in source.read(name.replace('images/', 'labels/')[:-3] + 'txt').splitlines():
                pts = np.array(line.split()[1:], float).reshape(-1, 2) * [im.width, im.height]
                a, b = pts.min(0), pts.max(0)
                if min(b-a) >= 24:
                    patches.append(crop(im, (*a, *b)))
                    classes.append(0)
                    used.add(group)
                    break
            if len(used) == negatives:
                break
    if len(used) != negatives or not negatives:
        raise ValueError('Insufficient distinct training examples')
    return patches, torch.tensor(classes, dtype=torch.float32)


@torch.inference_mode()
def features(model, patches, *, batch_size=32):
    rows = []
    for i in range(0, len(patches), batch_size):
        rgb = torch.from_numpy(np.stack(patches[i:i+batch_size])).permute(0, 3, 1, 2).float() / 255
        rows.extend(model(rgb.contiguous(), embed=[4, 6, 10]))
    return F.normalize(torch.stack(rows))


def fit(model, args):
    patches, y = training_crops(args.packages, args.bags, args.images)
    x = features(model, patches).clone()
    w = torch.zeros(x.shape[1], requires_grad=True)
    b = torch.zeros((), requires_grad=True)
    opt = torch.optim.LBFGS([w, b], max_iter=100, line_search_fn='strong_wolfe')
    def closure():
        opt.zero_grad()
        loss = F.binary_cross_entropy_with_logits(x @ w + b, y) + 0.0001 * w.square().sum()
        loss.backward()
        return loss
    opt.step(closure)
    torch.save({'w': w.detach(), 'b': b.detach()}, args.head)
    print(f'{int(y.sum())} suitcase and {int((1-y).sum())} parcel crops')


def apply(model, args):
    params = torch.load(args.head, map_location='cpu', weights_only=True)
    names = json.loads((args.dataset / 'names.json').read_text())
    frames = np.memmap(args.dataset / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with ExitStack() as stack:
        inputs = [stack.enter_context(args.predictions.open())]
        if args.baseline:
            inputs.append(stack.enter_context(args.baseline.open()))
        out = stack.enter_context(args.output.open('x'))
        for i, (name, line, *original) in enumerate(zip(names, *inputs, strict=True)):
            row = json.loads(line)
            if row['image'] != name:
                raise ValueError('Frame order differs')
            prefix = []
            if original:
                base = json.loads(original[0])
                prefix = base['runs']
                if base['image'] != name or row['runs'][:len(prefix)] != prefix:
                    raise ValueError('Candidate does not preserve baseline frame and mask prefix')
            runs = [r for r in row['runs'][len(prefix):] if r]
            patches = []
            im = Image.fromarray(frames[i])
            for r in runs:
                start, length = np.asarray(r).reshape(-1, 2).T
                x, y = start % 304, start // 304
                patches.append(crop(im, (x.min(), y.min(), (x+length).max(), y.max()+1)))
            if patches:
                scores = (features(model, patches) @ params['w'] + params['b']).sigmoid()
                keep = scores <= .1 if args.require_parcel else scores < .9
                runs = [r for r, accepted in zip(runs, keep, strict=True) if accepted]
            out.write(json.dumps({'image':name, 'runs':prefix + runs}, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backbone', type=Path)
    parser.add_argument('head', type=Path)
    sub = parser.add_subparsers(dest='command', required=True)
    train = sub.add_parser('fit')
    for key in ('packages', 'bags', 'images'):
        train.add_argument(key, type=Path)
    check = sub.add_parser('apply')
    for key in ('dataset', 'predictions', 'output'):
        check.add_argument(key, type=Path)
    check.add_argument('--baseline', type=Path, help='Preserve native mask prefix and classify only additions')
    check.add_argument('--require-parcel', action='store_true',
                       help='Require positive parcel evidence (suitcase probability <= 0.10)')
    args = parser.parse_args()
    torch.set_num_threads(3)
    if not args.backbone.is_file():
        parser.error('Expected an existing local YOLO11n segmentation checkpoint')
    net = YOLO(str(args.backbone)).model.cpu().eval()
    (fit if args.command == 'fit' else apply)(net, args)
