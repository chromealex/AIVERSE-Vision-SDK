"""Choose a parcel-mask confidence threshold using only the prepared validation split."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


TOOLS = Path(__file__).resolve().parent
THRESHOLDS = (.25, .35, .45, .55, .65, .75)


def select(trials):
    qualified = [row for row in trials if row['precision'] >= .95]
    if qualified:
        return max(qualified, key=lambda row: row['recall'])
    return max(trials, key=lambda row: row['f0.5'])


def calibrate(weights, dataset, size):
    names = json.loads((dataset/'names.json').read_text())
    if len(names) != 147 or len(set(names)) != 147 or not all(n.startswith('images/val/') and '_wugu20230215_' in n for n in names):
        raise ValueError('Expected the Package-Seg development split')
    trials = []
    with tempfile.TemporaryDirectory() as tmp:
        predictions = Path(tmp)/'predictions.jsonl'
        result = Path(tmp)/'score.json'
        for threshold in THRESHOLDS:
            subprocess.run([sys.executable, TOOLS/'parcel_instance_masks.py', weights, dataset,
                            predictions, '--image-size', str(size), '--confidence', str(threshold)], check=True, stdout=sys.stderr)
            subprocess.run(['node', TOOLS/'full-frame-mask-score.cjs', dataset, predictions, result],
                           check=True, stdout=subprocess.DEVNULL)
            metrics = json.loads(result.read_text())['metrics']
            p, r = metrics['precision'], metrics['recall']
            trials.append({'threshold': threshold, 'precision': p, 'recall': r,
                           'f0.5': 1.25*p*r/(.25*p+r) if r else 0})
    return {'selected': select(trials)['threshold'], 'trials': trials}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--size', type=int, default=480)
    args = parser.parse_args()
    print(json.dumps(calibrate(args.weights, args.dataset, args.size), indent=2))
