"""Measure repeated full exports, including startup and decoded video checks."""
import argparse
import json
from pathlib import Path
from statistics import median

from compare_pose_runs import compare
from readiness import LENGTHS


def summarize(pairs):
    if len(pairs) < 2:
        raise ValueError('Provide at least two pairs of complete exports')
    paths = [path.resolve() for pair in pairs for path in pair]
    if len(set(paths)) != len(paths):
        raise ValueError('Each run needs a separate folder')
    runs = [compare(a, b, verify_video=True) for a, b in pairs]
    def evidence(path):
        fields = ('before', 'after', 'badges', 'matched_boxes', 'prior_boxes',
                  'tiles', 'baseline', 'confirmed', 'grid_added', 'duplicates_removed')
        rows = map(json.loads, (path / 'frames.jsonl').read_text().splitlines())
        return {(r['key'], r['i']): [r.get(k) for k in fields] for r in rows}
    for run, (a, b) in zip(runs, pairs, strict=True):
        left, right = evidence(a), evidence(b)
        run['changedEvidence'] = [list(k) for k in sorted(left) if left[k] != right[k]]
    frames = sum(LENGTHS.values())
    def rate(run, side):
        field = ('before', 'after')[side]
        return frames / sum(n / run['cameras'][key][field] for key, n in LENGTHS.items())
    def series(values):
        ratios = [b / a for a, b in values]
        return dict(pairs=values, medianSpeedup=median(ratios),
                    fasterInEveryPair=all(value > 1 for value in ratios))
    def unchanged(run):
        video = run['videoComparison']
        return (not run['changedEvidence'] and not run['changes'] and video['identicalPixels'] and
                all(not c['changedBadgeRecordsAt'] for c in video['clips'].values()))
    return dict(framesPerRun=frames, unchangedInEveryPair=all(map(unchanged, runs)),
                reachesPlaybackRate=all(r['everyClipAtPlaybackRate'] for r in runs),
                exportFps=series([r['wallFps'] for r in runs]),
                excludingStartupFps=series([[rate(r, i) for i in (0, 1)] for r in runs]),
                cameras={key: series([[r['cameras'][key][f] for f in ('before', 'after')]
                                      for r in runs]) for key in LENGTHS},
                runs=runs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pair', nargs=2, type=Path, action='append', required=True,
                        metavar=('BASELINE', 'CANDIDATE'))
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = summarize(args.pair)
    with args.output.open('x') as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write('\n')
    print('Identical measured results and rendered frames:', result['unchangedInEveryPair'])
    print('Median paired export speedup:', result['exportFps']['medianSpeedup'])
    print('Every camera at 12 FPS in every candidate run:', result['reachesPlaybackRate'])
