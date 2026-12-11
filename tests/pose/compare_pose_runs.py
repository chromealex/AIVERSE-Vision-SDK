"""Compare complete five-clip runs. Annotation indices are local to one frame."""
import argparse
import json
from pathlib import Path

from readiness import audit_folder


def compare(baseline, candidate, *, verify_video=False):
    runs = [audit_folder(path, write=False) for path in (baseline, candidate)]
    for _, report in runs:
        if 'figureDetails' not in report or 'wallSeconds' not in report:
            raise ValueError('Both runs need frame-local matches and complete export timings')
    (rows_a, a), (rows_b, b) = runs
    original = {(row['key'], row['i']): row for row in rows_a}
    changes = []
    regressions = []
    for row in sorted(rows_b, key=lambda r: (r['key'], r['i'])):
        key, index = row['key'], row['i']
        old = original[key, index]
        before, after = (set(r.get('matched_boxes', [])) for r in (old, row))
        delta = row['after'] - old['after']
        flags = []
        if before - after:
            flags.append('lostMatch')
        if key == 'empty' and delta > 0:
            flags.append('emptyDetection')
        elif 'reference' in row and delta > len(after) - len(before):
            flags.append('moreUnverified')
        if 'tiles' in row:
            for field in ('correct', 'correct_at_5pct'):
                if row['tiles'][field] < old['tiles'][field]:
                    flags.append('fewer_' + field)
            if row['tiles']['missing'] > old['tiles']['missing']:
                flags.append('moreMissingJoints')
        if delta or before != after or flags:
            change = dict(clip=key, frame=index, annotated='reference' in row or key == 'empty',
                          before=old['after'], after=row['after'], gained=sorted(after-before),
                          lost=sorted(before-after), regressions=flags)
            changes.append(change)
            if flags:
                regressions.append([key,index])

    cameras = {}
    for key, current in b['clips'].items():
        prior = a['clips'][key]
        cameras[key] = dict(before=prior['exportFps'], after=current['exportFps'],
                            reaches12=current['exportFps'] >= 12,
                            beforeMatched=prior['matched'], afterMatched=current['matched'],
                            labelled=current['figures'], emptyDetections=current['falseOnEmpty'])
    video = None
    if verify_video:
        from render_comparison import compare_videos
        current = {(row['key'], row['i']): row for row in rows_b}
        video = compare_videos(baseline, candidate, original, current)
    return dict(videoComparison=video, cameras=cameras, changes=changes, regressions=regressions,
                preservesMeasuredQuality=not regressions,
                everyClipAtPlaybackRate=all(c['reaches12'] for c in cameras.values()),
                wallFps=[report['total']['exportFps'] for _,report in runs],
                startupSeconds=[report['startupSeconds'] for _,report in runs],
                renderedFps=[report['total']['renderedFps'] for _,report in runs],
                sampleChecks=b['checks'],
                limitations=['Partial labels cannot establish precision.',
                             'Unlabelled changes need visual review. Equal counts can hide different poses.',
                             'Clip rates include export. Wall rates also include initialization.'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--verify-video', action='store_true',
                        help='Decode both sets of MP4 files and flag changed frames even at equal counts')
    args = parser.parse_args()
    result = compare(args.baseline, args.candidate, verify_video=args.verify_video)
    with args.output.open('x') as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write('\n')
    print('Frames with measured regressions:', len(result['regressions']))
    raise SystemExit(0 if result['preservesMeasuredQuality'] else 1)
