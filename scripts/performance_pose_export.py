"""Compare two tile_review.py output folders, adding --overlap-export only to the second run."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests' / 'pose'))
from readiness import audit_folder


def measure(path, overlap):
    rows, report = audit_folder(path, write=False)
    timing = json.loads((path / 'timing.json').read_text())
    if report['overlapExport'] != overlap:
        raise ValueError('Expected serial export followed by overlapping export')
    seconds = sum(timing['clips'].values())
    metrics = dict(startupSeconds=timing['startup'], exportSeconds=seconds,
                   exportFps=len(rows)/seconds, wallSeconds=timing['wall'],
                   coldFps=len(rows)/timing['wall'],
                   recognitionFps=1000*len(rows)/sum(r['total_ms'] for r in rows),
                   clipExportFps={k: v['exportFps'] for k, v in report['clips'].items()})
    return rows, metrics, timing.get('overlay')


def compare(serial, overlap):
    left, before, overlay = measure(serial, False)
    right, after, second = measure(overlap, True)
    if overlay != second:
        raise ValueError('Overlay stability changed')

    def content(row):
        return {k: v for k, v in row.items() if not k.endswith('_ms')}

    files = set()
    for a, b in zip(left, right, strict=True):
        if content(a) != content(b):
            raise ValueError(f"Different result at {a['key']} frame {a['i']}")
        files.add(f"{a['key']}.mp4")
        if 'reference' in a or 'tiles' in a:
            files.add(f"{a['key']}-{a['i']}.jpg")
    hashes = {}
    for name in sorted(files):
        data = (serial / name).read_bytes()
        if not data or data != (overlap / name).read_bytes():
            raise ValueError(f'Empty or different media file {name}')
        hashes[name] = sha256(data).hexdigest()
    return dict(frames=len(left), serial=before, overlap=after, identicalMedia=hashes,
                exportGainPct=100*(after['exportFps']/before['exportFps']-1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('serial', type=Path)
    parser.add_argument('overlap', type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.serial, args.overlap), indent=2, allow_nan=False))
