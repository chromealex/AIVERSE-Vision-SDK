"""Verify that batching preserved a complete offline render and its frame scores."""
import argparse
import hashlib
import json
from pathlib import Path

from readiness import audit_folder


def compare(serial, batch, *, fast=False, grid=False, prefetch=False):
    a, before = audit_folder(serial, write=False)
    b, after = audit_folder(batch, write=False)
    if prefetch:
        if (fast or grid or before['prefetch_grid'] or not after['prefetch_grid']
                or not before['parallel_grid'] or not after['parallel_grid']
                or before.get('overlapExport') != after.get('overlapExport')):
            raise ValueError('Expected parallel then prefetched grid runs in that order')
    elif before['prefetch_grid'] != after['prefetch_grid']:
        raise ValueError('Different grid prefetch modes')
    elif grid:
        if (fast or before['parallel_grid'] or not after['parallel_grid'] or
                not before['retail_grid'] or before.get('overlapExport') != after.get('overlapExport')):
            raise ValueError('Expected serial and parallel grid runs in that order')
    elif fast:
        if not (before['batch_tiles'] and after['batch_tiles']
                and not before['fast_batches'] and after['fast_batches']):
            raise ValueError('Expected regular and fast batch runs in that order')
    elif before['batch_tiles'] or not after['batch_tiles'] or after['fast_batches']:
        raise ValueError('Expected serial and batched runs in that order')
    if before['parallel_tiles'] or before['provider'] != 'coreml':
        raise ValueError('Expected serial Core ML baseline')
    if not all('wallSeconds' in report for report in (before, after)):
        raise ValueError('Both runs require export timings')

    modes = () if prefetch else ('parallel_grid',) if grid else ('batch_tiles', 'fast_batches')
    def measured(row):
        return {k: v for k, v in row.items() if not k.endswith('_ms') and k not in modes}

    files = {f'{name}.mp4' for name in before['clips']}
    for x, y in zip(a, b, strict=True):
        if measured(x) != measured(y):
            raise ValueError(f"Different result at {x['key']} frame {x['i']}")
        if 'reference' in x or 'tiles' in x:
            files.add(f"{x['key']}-{x['i']}.jpg")

    digests = {}
    for name in sorted(files):
        left, right = (folder / name for folder in (serial, batch))
        data = left.read_bytes()
        if not data or data != right.read_bytes():
            raise ValueError(f'Different or empty render: {name}')
        digests[name] = hashlib.sha256(data).hexdigest()

    def summary(report):
        return dict(wallSeconds=report['wallSeconds'], startupSeconds=report['startupSeconds'],
                    checks=report['checks'], total=report['total'],
                    clipFps={k: v['renderedFps'] for k, v in report['clips'].items()})

    if prefetch:
        return dict(frames=len(a), identicalMedia=digests, parallel=summary(before), prefetched=summary(after))
    if grid:
        return dict(frames=len(a), identicalMedia=digests, serial=summary(before), parallel=summary(after))
    if fast:
        return dict(frames=len(a), identicalMedia=digests, regular=summary(before), fast=summary(after))
    return dict(frames=len(a), identicalMedia=digests, serial=summary(before), batch=summary(after))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('serial', type=Path)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--fast', action='store_true', help='Compare normal and accelerated batches')
    parser.add_argument('--grid', action='store_true', help='Compare serial and parallel retail grid passes')
    parser.add_argument('--prefetch', action='store_true', help='Compare parallel and prefetched grids')
    args = parser.parse_args()
    print(json.dumps(compare(args.serial, args.batch, fast=args.fast, grid=args.grid, prefetch=args.prefetch), indent=2, allow_nan=False))
