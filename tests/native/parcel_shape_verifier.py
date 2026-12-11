"""Fit a parcel mask verifier on training proposals, then filter disjoint additions."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
import torch
from torch import nn


def mask_for(runs):
    mask = np.zeros(304 * 304, np.uint8)
    for start, length in zip(runs[::2], runs[1::2], strict=True):
        if start < 0 or length <= 0 or start + length > mask.size or start % 304 + length > 304:
            raise ValueError('Out-of-bounds mask run')
        mask[start:start+length] = 1
    return mask.reshape(304, 304)


def features(image, mask):
    x, y, w, h = cv2.boundingRect(mask)
    roi = np.s_[max(0,y-3):y+h+3, max(0,x-3):x+w+3]
    local = mask[roi]
    rgb = image[roi]
    inner = rgb[local > 0]
    ring = cv2.dilate(local, np.ones((5, 5), np.uint8)) - local
    outer = rgb[ring > 0]
    if not len(outer):
        outer = inner
    contours, _ = cv2.findContours(local, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    perimeter = sum(cv2.arcLength(c, True) for c in contours)
    return [w, h, w/h, len(inner)/(w*h), perimeter/np.sqrt(len(inner)), len(contours),
            *inner.mean(0), *inner.std(0), *outer.mean(0), *outer.std(0),
            *np.abs(inner.mean(0) - outer.mean(0))]


def spatial_features(image, mask):
    """Add a 4x4 grid of foreground occupancy and unsigned edge orientations."""
    vector = features(image, mask)
    x, y, w, h = cv2.boundingRect(mask)
    roi = np.s_[y:y+h, x:x+w]
    gray = cv2.cvtColor(image[roi], cv2.COLOR_RGB2GRAY)
    patch = cv2.resize(gray, (32,32), interpolation=cv2.INTER_AREA).astype(np.float32)
    visible = cv2.resize(mask[roi], (32,32), interpolation=cv2.INTER_NEAREST) != 0
    gx = cv2.Sobel(patch, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(patch, cv2.CV_32F, 0, 1)
    strength, angle = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    orientation = np.floor((angle % 180) / 30).astype(int).clip(0,5)
    for row in range(0,32,8):
        for col in range(0,32,8):
            cell = np.s_[row:row+8, col:col+8]
            inside = visible[cell]
            histogram = np.bincount(orientation[cell][inside], weights=strength[cell][inside], minlength=6)
            vector.append(inside.mean())
            vector.extend(histogram / max(1., histogram.sum()))
    return vector


def replay(dataset, predictions):
    names = json.loads((dataset/'names.json').read_text())
    images = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with predictions.open() as stream:
        for name, image, line in zip(names, images, stream, strict=True):
            row = json.loads(line)
            if row['image'] != name:
                raise ValueError('Proposal and source frames differ')
            yield name, image, row['runs']


def classifier(width):
    return nn.Sequential(nn.Linear(width, 32), nn.ReLU(), nn.Linear(32, 1))


def fit(args):
    scored = json.loads(args.scores.read_text())['frames']
    x, y = [], []
    for (name, image, candidates), row in zip(replay(args.dataset, args.proposals), scored, strict=True):
        if not name.startswith('images/train/') or row['image'] != name:
            raise ValueError('Expected aligned training data')
        for runs, iou in zip(candidates, row['mask'], strict=True):
            if runs:
                x.append(features(image, mask_for(runs)))
                y.append(int(iou >= .5))
    if args.negatives:
        dataset, proposals = args.negatives
        polygons = json.loads((dataset/'polygons.json').read_text())
        excluded = set(args.exclude_source)
        sources = set()
        added = 0
        for (name, image, candidates), refs in zip(replay(dataset, proposals), polygons, strict=True):
            if refs:
                raise ValueError('Negative clips must be annotated as parcel-free')
            source, separator, time = name.rpartition('@')
            if not separator or not time:
                raise ValueError('Expected source@timestamp in negative replay')
            sources.add(source)
            if source in excluded:
                continue
            for runs in candidates:
                if runs:
                    x.append(features(image, mask_for(runs)))
                    y.append(0)
                    added += 1
        if not added or not excluded.issubset(sources):
            raise ValueError('Check negative proposals and excluded source names')
        print(f'{added} additional negative masks from {len(sources-excluded)} recordings')
    elif args.exclude_source:
        raise ValueError('Source exclusion requires a negative dataset')
    if len(set(y)) != 2:
        raise ValueError('Both positive and negative training masks are required')
    torch.manual_seed(2612)
    values = torch.tensor(np.asarray(x), dtype=torch.float32)
    labels = torch.tensor(y, dtype=torch.float32)
    mean, scale = values.mean(0), values.std(0).clamp_min(.01)
    values = (values - mean) / scale
    net = classifier(values.shape[1])
    opt = torch.optim.AdamW(net.parameters(), lr=.005)
    for _ in range(100):
        opt.zero_grad()
        loss = nn.functional.binary_cross_entropy_with_logits(net(values).flatten(), labels)
        loss.backward()
        opt.step()
    torch.save(dict(mean=mean, scale=scale, weights=net.state_dict()), args.model)
    print(f'{sum(y)} matched and {len(y)-sum(y)} unmatched training proposals')


class PrototypeFeatures:
    """Pool the current image's frozen FastSAM mask prototypes inside each proposal."""

    def __init__(self, sam):
        if sam is None:
            raise ValueError('This classifier requires a FastSAM inference session')
        self.planes = None
        sam.model.model[-1].proto.register_forward_hook(self.capture)

    def capture(self, module, inputs, output):
        self.planes = output.detach().cpu().numpy()[0]

    def __call__(self, image, mask):
        height, width = mask.shape
        _, rows, cols = self.planes.shape
        gain = min(rows / height, cols / width)
        dx, dy = (cols - width * gain) / 2, (rows - height * gain) / 2
        planes = self.planes[:, round(dy-.1):rows-round(dy+.1), round(dx-.1):cols-round(dx+.1)]
        _, crop_height, crop_width = planes.shape
        weights = cv2.resize(mask.astype(np.float32), (crop_width, crop_height), interpolation=cv2.INTER_AREA)
        pooled = np.einsum('chw,hw->c', planes, weights) / weights.sum()
        return [*features(image, mask), *pooled]


def scorer(model, sam=None):
    state = torch.load(model, map_location='cpu', weights_only=True)
    net = classifier(len(state['mean']))
    net.load_state_dict(state['weights'])
    net.eval()

    @torch.inference_mode()
    def score(batch):
        values = torch.tensor(np.asarray(batch), dtype=torch.float32)
        return net((values - state['mean']) / state['scale']).flatten().sigmoid()
    if state.get('prototype'):
        score.features = PrototypeFeatures(sam)
    else:
        score.features = spatial_features if state.get('spatial') else features
    return score


def filter_native(args):
    score = scorer(args.model)
    with args.output.open('x') as out:
        for name, image, runs in replay(args.dataset, args.proposals):
            nonempty = [r for r in runs if r]
            if nonempty:
                probabilities = score([score.features(image, mask_for(r)) for r in nonempty])
                nonempty = [r for r, prob in zip(nonempty, probabilities, strict=True)
                            if prob >= args.threshold]
            print(json.dumps(dict(image=name, runs=nonempty), separators=(',', ':')), file=out)


def apply(args):
    score = scorer(args.model)
    with args.baseline.open() as base, args.output.open('x') as out:
        for (name, image, candidates), line in zip(replay(args.dataset, args.proposals), base, strict=True):
            original = json.loads(line)
            if name != original['image']:
                raise ValueError('Native replay out of order')
            occupied = np.zeros((304, 304), np.uint8)
            for runs in original['runs']:
                occupied |= mask_for(runs)
            additions, x = [], []
            for runs in candidates:
                mask = mask_for(runs)
                if runs and not (occupied & mask).any():
                    additions.append(runs)
                    x.append(score.features(image, mask))
            if x:
                accepted = score(x) >= .9
                original['runs'].extend(r for r, keep in zip(additions, accepted, strict=True) if keep)
            print(json.dumps(original, separators=(',', ':')), file=out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('dataset', 'proposals', 'model'):
        parser.add_argument(key, type=Path)
    sub = parser.add_subparsers(dest='command', required=True)
    training = sub.add_parser('fit')
    training.add_argument('scores', type=Path)
    training.add_argument('--negatives', type=Path, nargs=2, metavar=('DATASET', 'PROPOSALS'))
    training.add_argument('--exclude-source', action='append', default=[])
    p = sub.add_parser('apply')
    p.add_argument('baseline', type=Path)
    p.add_argument('output', type=Path)
    f = sub.add_parser('filter-native')
    f.add_argument('output', type=Path)
    f.add_argument('--threshold', type=float, choices=(.1, .5), default=.1)
    args = parser.parse_args()
    {'fit': fit, 'apply': apply, 'filter-native': filter_native}[args.command](args)
