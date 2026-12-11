"""Choose a parcel-mask confidence threshold using only the prepared validation split."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys
import tempfile


TOOLS = Path(__file__).resolve().parent
THRESHOLDS = (.25, .35, .45, .55, .65, .75)


def select(trials, min_recall=None, min_precision=None):
    if min_precision is not None:
        if min_recall is not None or not 0 <= min_precision <= 1:
            raise ValueError('Specify a single floor between zero and one')
        eligible = [row for row in trials if row['precision'] >= min_precision]
        return max(eligible, key=lambda row: (row['recall'], row['precision']), default=None)
    if min_recall is not None:
        if not 0 <= min_recall <= 1:
            raise ValueError('Expected minimum recall between zero and one')
        eligible = [row for row in trials if row['recall'] >= min_recall]
        return max(eligible, key=lambda row: (row['precision'], row['recall']), default=None)
    qualified = [row for row in trials if row['precision'] >= .95]
    if qualified:
        return max(qualified, key=lambda row: row['recall'])
    return max(trials, key=lambda row: row['f0.5'])


def export_thresholds(weights, dataset, names, size, paths):
    import numpy as np
    from parcel_instance_masks import load_model, scored_batch
    model = load_model(weights)
    images = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with ExitStack() as stack:
        streams = {cut: stack.enter_context(path.open('w')) for cut, path in paths.items()}
        for i in range(0, len(names), 8):
            bgr = [np.ascontiguousarray(rgb[:, :, ::-1]) for rgb in images[i:i+8]]
            batch = scored_batch(model, bgr, 'cpu', image_size=size, confidence_threshold=min(paths))
            for name, (_, runs, scores) in zip(names[i:i+8], batch, strict=True):
                for cut, stream in streams.items():
                    # Higher-confidence masks already own all their pixels before lower ones.
                    count = np.count_nonzero(np.asarray(scores) > cut)
                    stream.write(json.dumps(dict(image=name, runs=runs[:count])) + '\n')


def calibrate(weights, dataset, size, single_pass=False, min_recall=None, min_precision=None, thresholds=None):
    if size <= 0:
        raise ValueError('Expected positive inference size')
    names = json.loads((dataset/'names.json').read_text())
    if len(names) != 147 or len(set(names)) != 147 or not all(n.startswith('images/val/') and '_wugu20230215_' in n for n in names):
        raise ValueError('Expected the Package-Seg development split')
    if thresholds is None:
        thresholds = THRESHOLDS if min_recall is None else (.05, .15, *THRESHOLDS)
    elif not thresholds or not all(0 < cut < 1 for cut in thresholds):
        raise ValueError('Expected confidence thresholds strictly between zero and one')
    thresholds = sorted(set(thresholds))
    trials = []
    with tempfile.TemporaryDirectory() as tmp:
        paths = {cut: Path(tmp)/f'{cut}.jsonl' for cut in thresholds}
        if single_pass:
            export_thresholds(weights, dataset, names, size, paths)
        result = Path(tmp)/'score.json'
        for threshold in thresholds:
            predictions = paths[threshold]
            if not single_pass:
                subprocess.run([sys.executable, TOOLS/'parcel_instance_masks.py', weights, dataset,
                                predictions, '--image-size', str(size), '--confidence', str(threshold)],
                               check=True, stdout=sys.stderr)
            subprocess.run(['node', TOOLS/'full-frame-mask-score.cjs', dataset, predictions, result],
                           check=True, stdout=subprocess.DEVNULL)
            metrics = json.loads(result.read_text())['metrics']
            p, r = metrics['precision'], metrics['recall']
            trials.append({'threshold': threshold, 'precision': p, 'recall': r,
                           'f0.5': 1.25*p*r/(.25*p+r) if r else 0})
    best = select(trials, min_recall, min_precision)
    return {'selected': best['threshold'] if best is not None else None, 'trials': trials}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--size', type=int, default=480)
    parser.add_argument('--single-pass', action='store_true', help='Reuse masks from the lowest threshold')
    parser.add_argument('--thresholds', type=float, nargs='+',
                        help='Search these confidence thresholds on development images')
    floor = parser.add_mutually_exclusive_group()
    floor.add_argument('--min-precision', type=float, help='Choose the highest recall meeting this development precision; null if none qualify')
    floor.add_argument('--min-recall', type=float, help='Choose the most precise cutoff meeting this development recall; null if none qualify')
    args = parser.parse_args()
    if args.min_recall is not None and not 0 <= args.min_recall <= 1:
        parser.error('--min-recall must be in [0, 1]')
    if args.min_precision is not None and not 0 <= args.min_precision <= 1:
        parser.error('--min-precision must be in [0, 1]')
    print(json.dumps(calibrate(args.weights, args.dataset, args.size, args.single_pass, args.min_recall, args.min_precision, args.thresholds), indent=2))
