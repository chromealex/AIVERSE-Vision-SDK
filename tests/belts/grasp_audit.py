"""Recompute grasp regression matches from box geometry, ignoring reported hits."""
import argparse
from pathlib import Path
import json


def iou(a, b):
    x, y, w, h = a
    l, t, u, v = b
    area = max(0, min(x+w, l+u)-max(x, l)) * max(0, min(y+h, t+v)-max(y, t))
    return area/(w*h+u*v-area)


def match(labels, boxes):
    for box in boxes:
        if len(box) != 4 or any(type(c) is not int for c in box):
            raise ValueError('Expected integer bounds')
        x, y, w, h = box
        if not (0 <= x < x+w <= 304 and 0 <= y < y+h <= 304):
            raise ValueError('Invalid parcel extent')
    pairs = sorted(((iou(a, b), i, j) for i, a in enumerate(boxes)
                    for j, b in enumerate(labels)), reverse=True)
    used, found = set(), set()
    for q, i, j in pairs:
        if q >= .5 and i not in used and j not in found:
            used.add(i)
            found.add(j)
    return found, [b for i, b in enumerate(boxes) if i not in used]


def audit(rows):
    clips = json.loads(Path(__file__).with_name('grasp-reference.json').read_text())['clips']
    refs = [(f"{c['file']}#{k}", v) for c in clips for k, v in c['frames'].items()]
    missed, extra = [], {}
    for (name, labels), row in zip(refs, rows, strict=True):
        if row['image'] != name:
            raise ValueError('Unexpected frame order')
        found, unused = match(labels, [b[:4] for b in row['boxes']])
        if unused:
            extra[name] = unused
        missed.extend([name, j] for j in range(len(labels)) if j not in found)
    return dict(reference=sum(len(v) for _, v in refs), handled=len(refs),
                handledMissed=sum(j == 0 for _, j in missed), missed=missed,
                unmatched=sum(map(len, extra.values())), extra=extra)


def compare(prior, result):
    lost = [m for m in result['missed'] if m not in prior['missed']]
    worse = [k for k, boxes in result['extra'].items() if len(boxes) > len(prior['extra'].get(k, []))]
    return dict(lost=lost, increasedUnmatchedFrames=worse, regressionFree=not (lost or worse))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    result = audit(json.loads(args.report.read_text())['frames'])
    if args.baseline:
        result.update(compare(audit(json.loads(args.baseline.read_text())['frames']), result))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result.get('regressionFree', True) else 1)
