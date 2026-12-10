"""Fit a separate parcel proposal checkpoint using confirmed Studio conveyor photos."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path

from PIL import Image, ImageOps
from extract import Frozen
from head import np, parcel_head, torch
from parcel_targets import add_polygon, criterion
from dual import DualDetector
from neighbours import overlap


def examples(doc):
    if doc.get('format') != 'aiverse.review.1' or not 1 <= len(doc['photos']) <= 500:
        raise ValueError('Expected a Studio review dataset')
    seen, groups = set(), {}
    for row in doc['photos']:
        group, split = row['source'], row['split']
        if not group or split not in ('train', 'val', 'test') or groups.setdefault(group, split) != split:
            raise ValueError('Invalid or mixed source split')
        if split == 'test' or row['reviewed'] is not True:
            continue
        objects = row['objects']
        if any(o['kind'] != 'parcel' for o in objects):
            continue
        target = np.zeros((5, 32, 32), np.float32)
        for obj in objects:
            pts = np.asarray(obj['points'], dtype=float)
            if (pts.ndim != 2 or pts.shape[1] != 2 or not 3 <= len(pts) <= 2048
                    or not np.isfinite(pts).all() or pts.min() < 0 or pts.max() > 1):
                raise ValueError('Invalid parcel polygon')
            x, y = pts.T
            if abs(x @ np.roll(y, 1) - y @ np.roll(x, 1)) <= 1e-8:
                raise ValueError('Degenerate parcel polygon')
            add_polygon(target, pts)
        if objects and not target[0].any():
            raise ValueError('Parcels too small for this model')
        data = base64.b64decode(row['image'].split(',', 1)[1], validate=True)
        with Image.open(io.BytesIO(data), formats=('JPEG', 'PNG', 'WEBP')) as im:
            if im.width * im.height > 16000000 or max(im.size) > 8192 or getattr(im, 'is_animated', False):
                raise ValueError('Expected a single photograph')
            rgb = ImageOps.exif_transpose(im).convert('RGB').resize((304, 304), Image.Resampling.BILINEAR)
        digest = hashlib.sha256(rgb.tobytes()).digest()
        if digest in seen:
            raise ValueError('Repeated training or validation photograph')
        seen.add(digest)
        boxes = []
        for obj in objects:
            points = np.array(obj['points']) * 304
            lo, hi = points.min(0), points.max(0)
            boxes.append([*lo, *(hi-lo)])
        yield split, np.array(rgb), target, boxes


def compare_boxes(predictions, truth):
    pairs = sorted(((overlap(a, b), i, j) for i,a in enumerate(predictions)
                    for j,b in enumerate(truth)), reverse=True)
    used, hit = set(), set()
    for iou, i, j in pairs:
        if iou >= .5 and i not in used and j not in hit:
            used.add(i)
            hit.add(j)
    return len(hit), len(predictions)-len(hit)


def evaluate(detector, rows):
    matched = false = expected = 0
    for split, image, _, truth in rows:
        if split != 'val':
            continue
        x = torch.from_numpy(image).permute(2, 0, 1).unsqueeze(0).contiguous()
        hits, extra = compare_boxes(detector(x)[0], truth)
        matched += hits
        false += extra
        expected += len(truth)
    return dict(matched=matched, false=false, missed=expected-matched)


def improved(before, after):
    return (after['matched'] > 0 and after['matched'] >= before['matched']
            and after['false'] <= before['false']
            and (after['matched'] > before['matched'] or after['false'] < before['false']))


def train(dataset, backbone, initial, output, epochs):
    if output.exists() or dataset.stat().st_size > 48*1024*1024 or not 1 <= epochs <= 30:
        raise ValueError('Use a new checkpoint path, at most 48 MiB of data and 1–30 epochs')
    torch.manual_seed(535)
    torch.set_num_threads(4)
    rows = list(examples(json.loads(dataset.read_bytes())))
    if not all(any(split == key and y[0].any() for split, _, y, _ in rows) for key in ('train', 'val')):
        raise ValueError('Confirm parcel examples from separate training and validation sources')
    encoder = Frozen(backbone, 'cpu')
    model = parcel_head().eval()
    model.load_state_dict(torch.load(initial, weights_only=True, map_location='cpu'))
    # Adapt only the final parcel prediction layer. Freeze normalization statistics.
    model.requires_grad_(False)
    model[-1].requires_grad_(True)
    batches = {'train': [], 'val': []}
    with torch.no_grad():
        for split, image, target, _ in rows:
            x = torch.from_numpy(image).permute(2, 0, 1).unsqueeze(0).contiguous()
            batches[split].append((model[:-1](encoder(x).half().float()), torch.from_numpy(target)[None]))
    def loss(split):
        x, y = zip(*batches[split])
        return criterion(model[-1](torch.cat(x)), torch.cat(y))
    opt = torch.optim.AdamW(model[-1].parameters(), lr=.0003)
    with torch.no_grad():
        baseline = loss('val').item()
    best, state = float('inf'), None
    for _ in range(epochs):
        opt.zero_grad()
        loss('train').backward()
        opt.step()
        with torch.no_grad():
            score = loss('val').item()
        if score < best:
            best, state = score, {k: v.clone() for k,v in model.state_dict().items()}
    if not np.isfinite([baseline, best]).all():
        raise ValueError('Non-finite training result')
    detector = DualDetector(backbone, 'cpu', parcel_weights=initial)
    before = evaluate(detector, rows)
    detector.models[0][1].load_state_dict(state)
    after = evaluate(detector, rows)
    report = dict(before=before, after=after, train=len(batches['train']), val=len(batches['val']),
                  baselineLoss=baseline, candidateLoss=best, saved=best < baseline and improved(before, after))
    if report['saved']:
        with output.open('xb') as f:
            torch.save(state, f)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--backbone', type=Path, required=True)
    parser.add_argument('--initial', type=Path, default=Path(__file__).with_name('head.pt'))
    parser.add_argument('--epochs', type=int, default=5)
    print(json.dumps(train(**vars(parser.parse_args()))))
