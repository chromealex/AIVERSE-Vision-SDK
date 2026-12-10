"""Diagnose missed Package-Seg masks without mixing reference boxes into predictions."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def load(path):
    return json.loads(path.read_text())


def diagnose(split, predictions):
    names, boxes = load(split/'names.json'), load(split/'test.json')
    actual = load(predictions)['frames']
    if names != [r['image'] for r in actual] or len(names) != len(boxes):
        raise ValueError('Mismatched split or frame order')
    manual = []
    for image, row in zip(names, boxes):
        bounds = []
        for x, y, w, h in row:
            l, t, r, b = map(round, [x, y, x+w, y+h])
            if not (0 <= l < r <= 304 and 0 <= t < b <= 304):
                raise ValueError('Invalid reference box')
            bounds.append([l, t, r-l, b-t])
        manual.append(dict(image=image, expected=len(row), boxes=bounds))
    with TemporaryDirectory() as work:
        source, result = Path(work)/'manual.json', Path(work)/'masks.json'
        source.write_text(json.dumps(dict(frames=manual)))
        subprocess.run(['node', str(Path(__file__).with_name('mask-audit.cjs')),
                        str(split), str(source), str(result), '--cached'],
                       check=True, stdout=subprocess.DEVNULL)
        reference = load(result)['frames']
    groups = {k: dict(labels=0, matched=0, referenceOnly=0, missedByBoth=0, predictionOnly=0)
              for k in ('border', 'smallInterior', 'otherInterior')}
    for row, a, b in zip(boxes, actual, reference, strict=True):
        if a['image'] != b['image'] or len(row) != a['expected']:
            raise ValueError('Inconsistent frame metadata')
        for (x, y, w, h), hit, ref in zip(row, a['detected'], b['detected'], strict=True):
            if type(hit) is not bool or type(ref) is not bool:
                raise ValueError('Expected boolean instance matches')
            key = ('border' if min(x, y, 304-x-w, 304-y-h) < 2 else
                   'smallInterior' if min(w, h) < 24 else 'otherInterior')
            g = groups[key]
            g['labels'] += 1
            g['matched'] += hit
            g['referenceOnly'] += ref and not hit
            g['missedByBoth'] += not (ref or hit)
            g['predictionOnly'] += hit and not ref
    return dict(diagnosticOnly=True, groups=groups)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('split', type=Path)
    parser.add_argument('masks', type=Path)
    args = parser.parse_args()
    print(json.dumps(diagnose(args.split, args.masks), indent=2))
