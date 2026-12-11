"""Audit a fixed five-clip pose run. Partial boxes cannot establish precision."""
import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
LENGTHS = {'shop': 79, 'dock-1': 18, 'dock-2': 18, 'new': 24, 'empty': 18}


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError('Expected a nonnegative integer count')
    return value


def latency(rows):
    # Per-frame compute time, not end-to-end video latency or lookahead.
    costs = sorted(r['total_ms'] + r['render_ms'] for r in rows)
    result = dict(p95Ms=costs[math.ceil(.95 * len(costs))-1],
                  withinBudget=sum(t <= 1000/12 for t in costs),
                  meanRenderMs=sum(r['render_ms'] for r in rows)/len(rows))
    if any('raw_ms' in r for r in rows):
        for r in rows:
            raw = r.get('raw_ms')
            if type(raw) not in (int, float) or not 0 < raw <= r['total_ms']:
                raise ValueError('Invalid or missing full-frame duration')
        result.update(meanFullMs=sum(r['raw_ms'] for r in rows)/len(rows),
                      meanTilesMs=sum(r['total_ms']-r['raw_ms'] for r in rows)/len(rows))
    if any('grid_work_ms' in r for r in rows):
        for r in rows:
            work = r.get('grid_work_ms')
            if (not r.get('parallel_grid') or 'grid_ms' not in r or
                    type(work) not in (int,float) or not math.isfinite(work) or work < 0):
                raise ValueError('Invalid or missing prefetched grid timing')
        result['meanGridWorkMs'] = sum(r['grid_work_ms'] for r in rows)/len(rows)
    if any('grid_ms' in r for r in rows):
        for r in rows:
            ms = r.get('grid_ms')
            if ('grid_added' not in r or type(ms) not in (int,float) or
                    not math.isfinite(ms) or not 0 <= ms <= r['total_ms']-r.get('raw_ms',0)+.02):
                raise ValueError('Invalid or missing grid timing')
        result['meanGridMs'] = sum(r['grid_ms'] for r in rows)/len(rows)
    return result


def box_details(rows, boxes):
    """Report frame-local annotation indices only. No person identities."""
    changes = []
    for r in rows:
        k, i = r['key'], r['i']
        manual = boxes[k].get(str(i))
        paired = 'grid_added' in r and manual is not None
        if (('matched_boxes' in r) != (manual is not None) or
                ('prior_boxes' in r) != paired):
            raise ValueError('Incomplete figure details')
        if manual is None:
            continue
        def indices(field, total):
            ids = r[field]
            if (type(ids) is not list or len(ids) != r[total] or
                    any(type(j) is not int or not 0 <= j < len(manual) for j in ids) or
                    ids != sorted(set(ids))):
                raise ValueError('Invalid figure indices')
            return set(ids)
        found = indices('matched_boxes','tile_matches')
        before = indices('prior_boxes','prior_matches') if paired else found
        changes.append(dict(clip=k, frame=i, missed=sorted(set(range(len(manual)))-found),
                            gained=sorted(found-before), lost=sorted(before-found)))
    return sorted(changes, key=lambda a:(a['clip'],a['frame']))


def audit(rows):
    boxes = json.loads((HERE / 'video/pose-reference.json').read_text())
    points = {}
    for ref in json.loads((HERE / 'reference.json').read_text()):
        key = ref['clip'], ref['frame']
        points[key] = points.get(key, 0) + sum(map(len, ref['points'].values()))
    expected = {(k, i) for k, n in LENGTHS.items() for i in range(n)}
    rows = list(rows)
    seen = set()
    scales = set()
    verification = set()
    mirror_modes = set()
    parallel_modes = set()
    small_modes = set()
    confirmation_modes = set()
    grid_modes = set()
    grid_workers = set()
    compact_modes = set()
    reuse_modes = set()
    retry_modes = set()
    prefetch = {'grid_work_ms' in r for r in rows}
    if len(prefetch) != 1:
        raise ValueError('Mixed grid prefetch modes')
    fast_modes = set()
    batch_modes = set()
    providers = set()
    per_clip = {}
    group_sizes = {}
    for row in rows:
        k, i = key = row['key'], count(row['i'])
        if key not in expected or key in seen:
            raise ValueError(f'Unexpected or repeated frame {key}')
        seen.add(key)
        provider = row.get('provider', 'cpu')
        if provider not in ('cpu', 'coreml'):
            raise ValueError('Unknown pose backend')
        providers.add(provider)
        parallel = row.get('parallel_tiles', False)
        if type(parallel) is not bool or (parallel and provider != 'coreml'):
            raise ValueError('Invalid parallel tile mode')
        parallel_modes.add(parallel)
        small = row.get('small_poses', False)
        if type(small) is not bool:
            raise ValueError('Invalid small pose mode')
        small_modes.add(small)
        batch = row.get('batch_tiles', False)
        if type(batch) is not bool or (batch and (parallel or provider != 'coreml')):
            raise ValueError('Invalid tile batch mode')
        fast = row.get('fast_batches', False)
        if type(fast) is not bool or (fast and not batch):
            raise ValueError('Invalid fast batch mode')
        fast_modes.add(fast)
        batch_modes.add(batch)
        scales.add(row.get('fraction', .40))
        mode = row.get('verify_moderate', False)
        if type(mode) is not bool:
            raise ValueError('Invalid verification mode')
        verification.add(mode)
        mirror = row.get('mirror_check', False)
        if type(mirror) is not bool:
            raise ValueError('Invalid mirror mode')
        mirror_modes.add(mirror)
        metrics = per_clip.setdefault(k, dict(frames=0, figures=0, matched=0, missed=0,
            unverified=0, falseOnEmpty=0, falseFrames=0, joints=0, hits=0, strict=0,
            priorMatched=0, missing=0, outside=0, ms=0, groupFrames=0, groupComplete=0,
            groupPartial=0, groupNone=0))
        metrics['frames'] += 1
        n = count(row['after'])
        confirmation_modes.add('confirmed' in row)
        if 'confirmed' in row and (not small or count(row['confirmed']) > n):
            raise ValueError('Invalid adjacent confirmation count')
        grid_modes.add('grid_added' in row)
        parallel_grid = row.get('parallel_grid', False)
        if type(parallel_grid) is not bool or (parallel_grid and ('grid_added' not in row or provider != 'coreml')):
            raise ValueError('Invalid parallel grid mode')
        grid_workers.add(parallel_grid)
        compact = row.get('compact_grid', False)
        if type(compact) is not bool or (compact and 'grid_added' not in row):
            raise ValueError('Invalid compact grid mode')
        compact_modes.add(compact)
        retry = row.get('retry_small', False)
        if type(retry) is not bool or (retry and 'grid_added' not in row):
            raise ValueError('Invalid small pose retry mode')
        retry_modes.add(retry)
        reuse = 'skipped_empty_tiles' in row
        reuse_modes.add(reuse)
        skipped = count(row.get('skipped_empty_tiles', 0))
        if reuse and ('grid_added' not in row or skipped > (8 if compact else 15)
                      or (i == 0 and skipped)):
            raise ValueError('Invalid empty tile reuse')
        metrics['skippedEmptyTiles'] = metrics.get('skippedEmptyTiles', 0) + skipped
        added = count(row.get('grid_added',0))
        if 'grid_added' in row and ('confirmed' not in row or added + row['confirmed'] > n):
            raise ValueError('Invalid grid supplement count')
        metrics['gridAdded'] = metrics.get('gridAdded',0) + added
        metrics['confirmed'] = metrics.get('confirmed', 0) + row.get('confirmed', 0)
        for field in ('total_ms', 'render_ms'):
            t = row[field]
            if type(t) not in (int, float) or not math.isfinite(t) or t <= 0:
                raise ValueError(f'Invalid duration for {key}')
            metrics['ms'] += t
        manual = boxes[k].get(str(i))
        if (manual is not None) != ('reference' in row):
            raise ValueError(f'Wrong figure annotation coverage for {key}')
        if ('prior_matches' in row) != (manual is not None and 'grid_added' in row):
            raise ValueError('Invalid prior figure coverage')
        if manual is not None:
            hits = count(row['tile_matches'])
            if count(row['reference']) != len(manual) or hits > min(n, len(manual)):
                raise ValueError(f'Invalid figure counts for {key}')
            if 'prior_matches' in row:
                prior = count(row['prior_matches'])
                if prior > min(n-added,len(manual)) or hits > prior + added:
                    raise ValueError('Invalid prior figure matches')
                metrics['priorMatched'] += prior
            metrics['figures'] += len(manual)
            metrics['matched'] += hits
            metrics['missed'] += len(manual) - hits
            if len(manual) >= 2:
                # A spare or duplicate pose cannot fill an unmatched reference.
                outcome = ('groupComplete' if hits == len(manual) else
                           'groupPartial' if hits else 'groupNone')
                size = group_sizes.setdefault(str(len(manual)), dict(
                    groupFrames=0, groupComplete=0, groupPartial=0, groupNone=0))
                for counter in (metrics, size):
                    counter['groupFrames'] += 1
                    counter[outcome] += 1
            if k != 'empty':
                metrics['unverified'] += n - hits
        if k == 'empty':
            metrics['falseOnEmpty'] += n
            metrics['falseFrames'] += int(n > 0)
        if (key in points) != ('tiles' in row):
            raise ValueError(f'Wrong joint annotation coverage for {key}')
        if key in points:
            stats = row['tiles']
            hits, strict, missing, outside = (count(stats[f]) for f in
                ('correct', 'correct_at_5pct', 'missing', 'outside'))
            if (count(stats['reference']) != points[key] or strict > hits
                    or hits + missing + outside != points[key] or hits + outside > 12*n):
                raise ValueError(f'Invalid joint counts for {key}')
            for field, value in zip(('joints','hits','strict','missing','outside'),
                                    (points[key],hits,strict,missing,outside)):
                metrics[field] += value
    if len(mirror_modes) != 1:
        raise ValueError('Mixed or missing mirror modes')
    if len(grid_modes) != 1 or len(grid_workers) != 1:
        raise ValueError('Mixed grid supplement modes')
    if len(confirmation_modes) != 1:
        raise ValueError('Mixed adjacent confirmation modes')
    if len(small_modes) != 1:
        raise ValueError('Mixed small pose modes')
    if len(compact_modes) != 1:
        raise ValueError('Mixed compact grid modes')
    if len(reuse_modes) != 1:
        raise ValueError('Mixed empty tile reuse modes')
    if len(retry_modes) != 1:
        raise ValueError('Mixed small pose retry modes')
    if len(fast_modes) != 1:
        raise ValueError('Mixed fast batch modes')
    if len(batch_modes) != 1:
        raise ValueError('Mixed tile batch modes')
    if len(parallel_modes) != 1:
        raise ValueError('Mixed or missing parallel tile modes')
    if len(providers) != 1:
        raise ValueError('Mixed or missing execution providers')
    if seen != expected or len(verification) != 1 or len(scales) != 1 or not scales <= {.25, .40}:
        raise ValueError('Incomplete run or inconsistent crop sizes')
    total = {field: sum(m[field] for m in per_clip.values()) for field in per_clip['shop']}
    for m in [*per_clip.values(), total]:
        m['groupCoverage'] = m['groupComplete']/m['groupFrames'] if m['groupFrames'] else None
        m['recall'] = m['matched']/m['figures'] if m['figures'] else None
        m['pck10'] = m['hits']/m['joints'] if m['joints'] else None
        m['pck05'] = m['strict']/m['joints'] if m['joints'] else None
        m['renderedFps'] = 1000*m['frames']/m['ms']
    total['latency'] = latency(rows)
    for k, metrics in per_clip.items():
        metrics['latency'] = latency([r for r in rows if r['key'] == k])
    checks = dict(figureRecall=all(m['recall'] >= .90 for m in per_clip.values() if m['figures']),
                  jointAccuracy=all(m['pck10'] >= .90 for m in per_clip.values() if m['joints']),
                  emptyControl=total['falseFrames'] == 0,
                  renderAtPlaybackRate=all(m['renderedFps'] >= 12 for m in per_clip.values()))
    # Box and joint references are separate samples. A per-camera PCK gate
    # only covers cameras with manually labelled joints.
    details = dict(jointEvidence={
        k: dict(annotatedFrames=sum(clip == k and n > 0 for (clip, _), n in points.items()),
                visiblePoints=m['joints'], correctPoints=m['hits'])
        for k, m in per_clip.items() if m['figures']
    })
    if any('matched_boxes' in r or 'prior_boxes' in r for r in rows):
        changes = box_details(rows, boxes)
        details['figureDetails'] = changes
        # Height is measured on the decoded frame at its reference resolution.
        by_height = {}
        for frame in changes:
            clip, index = frame['clip'], str(frame['frame'])
            for j, (_, top, _, bottom) in enumerate(boxes[clip][index]):
                height = bottom - top
                band = 'under32' if height < 32 else '32to63' if height < 64 else '64plus'
                group = by_height.setdefault(clip, {}).setdefault(band, dict(reference=0, matched=0))
                group['reference'] += 1
                group['matched'] += int(j not in frame['missed'])
        details['figureHeightPx'] = by_height
        if True in grid_modes:
            checks['gridPreservesMatches'] = not any(c['lost'] for c in changes)
    return dict(**details, reuse_empty_tiles=reuse_modes.pop(), retry_small=retry_modes.pop(), compact_grid=compact_modes.pop(), prefetch_grid=prefetch.pop(), parallel_grid=grid_workers.pop(), retail_grid=grid_modes.pop(), confirm_nearby=confirmation_modes.pop(), fast_batches=fast_modes.pop(), small_poses=small_modes.pop(), batch_tiles=batch_modes.pop(), parallel_tiles=parallel_modes.pop(), mirror_check=mirror_modes.pop(), groupSizes=group_sizes, provider=providers.pop(), fraction=scales.pop(), verify_moderate=verification.pop(), clips=per_clip, total=total, checks=checks,
                passedSampleChecks=all(checks.values()), precision=None,
                limitations=['Partial figure labels', 'Familiar clips', 'Decode and encode excluded'])


def audit_folder(folder, *, write=True):
    records = list(map(json.loads, (folder / 'frames.jsonl').read_text().splitlines()))
    report = audit(records)
    path = folder / 'timing.json'
    if path.exists():
        timing = json.loads(path.read_text())
        overlap = timing.get('overlap_export', False)
        if type(overlap) is not bool:
            raise ValueError('Invalid export mode')
        report['overlapExport'] = overlap
        clips = timing['clips']
        wall, startup = timing['wall'], timing['startup']
        if (set(clips) != set(LENGTHS)
                or any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0
                       for v in [wall, startup, *clips.values()])
                or wall + .001 < startup + sum(clips.values())):
            raise ValueError('Invalid wall clock measurements')
        for key, elapsed in clips.items():
            m = report['clips'][key]
            minimum = m['ms']
            if overlap:
                # The producer and writer can overlap, but each is serial.
                # A frame cannot be rendered before its own inference has finished.
                rows = sorted((r for r in records if r['key'] == key), key=lambda r: r['i'])
                producer = minimum = 0
                for row in rows:
                    producer += row['total_ms']
                    minimum = max(minimum, producer) + row['render_ms']
            if elapsed * 1000 + .02*m['frames'] < minimum:
                raise ValueError('Clip time shorter than frame processing')
            m['exportFps'] = m['frames'] / elapsed
        report['checks']['exportAtPlaybackRate'] = all(
            m['exportFps'] >= 12 for m in report['clips'].values())
        report['passedSampleChecks'] = all(report['checks'].values())
        report['total']['exportFps'] = report['total']['frames'] / wall
        report['wallSeconds'] = wall
        report['startupSeconds'] = startup
        report['limitations'][-1] = 'Export includes decoding, rendering, encoding and review images'
    else:
        report['checks']['exportAtPlaybackRate'] = None
        report['passedSampleChecks'] = False
        report['limitations'].append('Missing export timing for this run')
    if write:
        (folder / 'readiness.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    return records, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    _, result = audit_folder(folder)
    print(result['total'], result['checks'])
    raise SystemExit(0 if result['passedSampleChecks'] else 1)
