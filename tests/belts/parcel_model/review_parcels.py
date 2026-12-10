"""Fit a separate parcel proposal checkpoint using confirmed Studio conveyor photos."""
import argparse
import base64
import hashlib
import io
import json
import subprocess
from itertools import islice
from pathlib import Path

from PIL import Image, ImageOps
from extract import Frozen
from head import np, parcel_head, torch
from parcel_targets import add_polygon, criterion
from dual import DualDetector
from neighbours import overlap


def examples(doc, *, outlines=False):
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
        row = split, np.array(rgb), target, boxes
        yield (*row, objects) if outlines else row


def mosaics(rows):
    """Build four-photo training examples, using only eligible training rows."""
    train = [row for row in rows if row[0] == 'train']
    if len(train) < 4:
        raise ValueError('Mosaic training requires at least four confirmed training photos')
    rng = np.random.default_rng(541)
    for cut in (152, 112, 192, 132):
        order = rng.permutation(len(train))
        for start in range(0, len(train)-3, 4):
            canvas = Image.new('RGB', (304, 304))
            target = np.zeros((5, 32, 32), np.float32)
            labels = []
            for slot, index in enumerate(order[start:start+4]):
                _, rgb, _, _, objects = train[index]
                x, y = (cut if slot % 2 else 0), (cut if slot >= 2 else 0)
                w, h = (304-cut if x else cut), (304-cut if y else cut)
                image = Image.fromarray(rgb).resize((w, h), Image.Resampling.LANCZOS)
                canvas.paste(image, (x, y))
                for obj in objects:
                    poly = np.asarray(obj['points']) * [w, h] + [x, y]
                    lo, hi = poly.min(0), poly.max(0)
                    labels.append([*lo, *(hi-lo)])
                    add_polygon(target, poly / 304)
            # Never turn a positive photograph into an empty training target.
            if not labels or target[0].any():
                yield np.array(canvas), target, labels


def small_indices(boxes):
    return {i for i, (_, _, w, h) in enumerate(boxes) if w*h < 900}


def matched_boxes(predictions, truth):
    pairs = sorted(((overlap(a, b), i, j) for i,a in enumerate(predictions)
                    for j,b in enumerate(truth)), reverse=True)
    used, hit = set(), set()
    for iou, i, j in pairs:
        if iou >= .5 and i not in used and j not in hit:
            used.add(i)
            hit.add(j)
    return hit


def compare_boxes(predictions, truth):
    hits = matched_boxes(predictions, truth)
    return len(hits), len(predictions)-len(hits)


def predictions(detector, rows):
    return [detector(torch.from_numpy(image).permute(2, 0, 1).unsqueeze(0).contiguous())[0]
            for _, image, *_ in rows]


def compare_instances(expected, baseline, candidate):
    before, after = dict(matched=0, false=0, missed=0), dict(matched=0, false=0, missed=0)
    lost, extra = [], []
    for index, (n, old, new) in enumerate(zip(expected, baseline, candidate, strict=True)):
        for summary, (hits, count) in ((before, old), (after, new)):
            summary['matched'] += len(hits)
            summary['missed'] += n - len(hits)
            summary['false'] += count - len(hits)
        if old[0] - new[0]:
            lost.append(index)
        if new[1] - len(new[0]) > old[1] - len(old[0]):
            extra.append(index)
    return dict(before=before, after=after, lostFrames=lost, extraFalseFrames=extra)


def assess(validation, baseline, candidate):
    # The helper uses Studio's actual masks on the exact same RGB pixels.
    helper = Path(__file__).resolve().parents[1] / 'review-masks.cjs'
    mask_rows = []
    rows = zip(validation, baseline, candidate, strict=True)
    while chunk := list(islice(rows, 24)):
        batch = []
        for (_, image, _, _, objects), old, new in chunk:
            batch.append(dict(rgb=base64.b64encode(image.tobytes()).decode(),
                              polygons=[[v*304 for xy in o['points'] for v in xy] for o in objects],
                              boxes=[old, new]))
        try:
            result = subprocess.run(['node', str(helper)], input=json.dumps(batch), text=True,
                                    capture_output=True, check=True)
        except FileNotFoundError as exc:
            raise RuntimeError('Install Node.js to validate Studio parcel masks') from exc
        except subprocess.CalledProcessError as exc:
            raise RuntimeError('Studio mask validation failed: ' + exc.stderr[:1000]) from exc
        mask_rows.extend(json.loads(result.stdout))
    expected = [len(row[3]) for row in validation]
    def scores(boxes, variant):
        masks, rects = [], []
        for row, proposed, found in zip(validation, boxes, mask_rows, strict=True):
            rects.append((matched_boxes(proposed, row[3]), len(proposed)))
            masks.append((set(found[variant]), len(proposed)))
        return rects, masks
    a, b = scores(baseline, 0), scores(candidate, 1)
    reports = []
    small = [small_indices(row[3]) for row in validation]
    for x, y in zip(a, b, strict=True):
        report = compare_instances(expected, x, y)
        report['small'] = dict(expected=sum(map(len, small)))
        for key, scores_by_image in (('before', x), ('after', y)):
            report['small'][key] = sum(len(ids & hits) for ids, (hits, _) in
                                       zip(small, scores_by_image, strict=True))
        reports.append(report)
    return tuple(reports)


def accepts(boxes, masks, *, require_small=False):
    if require_small and masks['small']['after'] <= masks['small']['before']:
        return False
    for report in (boxes, masks):
        if report['lostFrames'] or report['extraFalseFrames']:
            return False
    return all(improved(r['before'], r['after']) for r in (boxes, masks))


def improved(before, after):
    return (after['matched'] > 0 and after['matched'] >= before['matched']
            and after['false'] <= before['false']
            and (after['matched'] > before['matched'] or after['false'] < before['false']))


def train(dataset, backbone, initial, output, epochs, mosaic=False):
    if output.exists() or dataset.stat().st_size > 48*1024*1024 or not 1 <= epochs <= 30:
        raise ValueError('Use a new checkpoint path, at most 48 MiB of data and 1–30 epochs')
    torch.manual_seed(535)
    torch.set_num_threads(4)
    rows = list(examples(json.loads(dataset.read_bytes()), outlines=True))
    if not all(any(split == key and y[0].any() for split, _, y, _, _ in rows) for key in ('train', 'val')):
        raise ValueError('Confirm parcel examples from separate training and validation sources')
    training = [r for r in rows if r[0] == 'train']
    validation = [r for r in rows if r[0] == 'val']
    if mosaic and not any(small_indices(r[3]) for r in validation):
        raise ValueError('Mosaic training needs small validation parcels to measure gains')
    encoder = Frozen(backbone, 'cpu')
    model = parcel_head().eval()
    model.load_state_dict(torch.load(initial, weights_only=True, map_location='cpu'))
    # Adapt only the final parcel prediction layer. Freeze normalization statistics.
    model.requires_grad_(False)
    model[-1].requires_grad_(True)
    batches = {'train': [], 'val': []}
    def encode(split, image, target):
        x = torch.from_numpy(image).permute(2, 0, 1).unsqueeze(0).contiguous()
        batches[split].append((model[:-1](encoder(x).half().float()), torch.from_numpy(target)[None]))
    generated = dict(images=0, labels=0, small=0)
    with torch.no_grad():
        for split, image, target, _, _ in rows:
            encode(split, image, target)
        if mosaic:
            for image, target, boxes in mosaics(rows):
                encode('train', image, target)
                generated['images'] += 1
                generated['labels'] += len(boxes)
                generated['small'] += len(small_indices(boxes))
            if not generated['small']:
                raise ValueError('No small parcels in training mosaics')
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
    baseline_boxes = predictions(detector, validation)
    detector.models[0][1].load_state_dict(state)
    boxes, masks = assess(validation, baseline_boxes, predictions(detector, validation))
    report = dict(**boxes, masks=masks, train=len(training), val=len(validation),
                  trainLabels=sum(len(r[3]) for r in training),
                  trainSmall=sum(len(small_indices(r[3])) for r in training), mosaics=generated,
                  baselineLoss=baseline, candidateLoss=best, saved=best < baseline and accepts(boxes, masks, require_small=mosaic))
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
    parser.add_argument('--mosaic', action='store_true',
                        help='Add smaller parcels from training photos and require a small-mask gain')
    parser.add_argument('--epochs', type=int, default=5)
    print(json.dumps(train(**vars(parser.parse_args()))))
