"""Verify that batching preserved a complete offline render and its frame scores."""
import argparse
import hashlib
import json
from pathlib import Path

from readiness import audit_folder


def compare(serial, batch, *, fast=False):
    a, before = audit_folder(serial, write=False)
    b, after = audit_folder(batch, write=False)
    if fast:
        if not (before['batch_tiles'] and after['batch_tiles']
                and not before['fast_batches'] and after['fast_batches']):
            raise ValueError('Expected regular and fast batch runs in that order')
    elif before['batch_tiles'] or not after['batch_tiles'] or after['fast_batches']:
        raise ValueError('Expected serial and batched runs in that order')
    if before['parallel_tiles'] or before['provider'] != 'coreml':
        raise ValueError('Expected serial Core ML baseline')
    if not all('wallSeconds' in report for report in (before, after)):
        raise ValueError('Both runs require export timings')

    def measured(row):
        return {k: v for k, v in row.items() if not k.endswith('_ms') and k not in ('batch_tiles', 'fast_batches')}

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

    if fast:
        return dict(frames=len(a), identicalMedia=digests, regular=summary(before), fast=summary(after))
    return dict(frames=len(a), identicalMedia=digests, serial=summary(before), batch=summary(after))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('serial', type=Path)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--fast', action='store_true', help='Compare normal and accelerated batches')
    args = parser.parse_args()
    print(json.dumps(compare(args.serial, args.batch, fast=args.fast), indent=2, allow_nan=False))
