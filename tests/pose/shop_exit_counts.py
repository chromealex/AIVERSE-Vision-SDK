"""Compare rendered Studio skeleton counts with CAVIAR annotations on exact export pixels."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from collections import Counter, defaultdict
from xml.etree import ElementTree

from mall_review import SHOP_EXIT, SHOP_EXIT_SHA
from process_video import decode_command


def hashes(command):
    report = subprocess.check_output([*command, '-f', 'framemd5', '-'], text=True)
    return [line.rsplit(',', 1)[-1].strip() for line in report.splitlines()
            if line and not line.startswith('#')]


def score(directory, review):
    name, annotation_name, _ = SHOP_EXIT
    source = directory / (name + '.mpg')
    annotation = directory / (annotation_name + '.xml')
    for path in (source, annotation):
        if hashlib.sha256(path.read_bytes()).hexdigest() != SHOP_EXIT_SHA[path.name]:
            raise ValueError(f'Unexpected file: {path.name}')
    labels = ElementTree.parse(annotation).getroot().findall('frame')
    original = hashes(['ffmpeg', '-v', 'error', '-i', source, '-vf', 'scale=640:480',
                       '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24'])
    counts = defaultdict(set)
    for digest, frame in zip(original, labels, strict=True):
        counts[digest].add(len(frame.findall('objectlist/object')))
    data = json.loads(review.read_text())
    cmd = decode_command(source, data['width'], data['height'], data['fps'])
    presented = hashes(cmd[:cmd.index('-f')])
    totals = defaultdict(Counter)
    for digest, row in zip(presented, data['frames'], strict=True):
        if len(counts[digest]) != 1:
            raise ValueError('Missing source pixels or ambiguous annotated count')
        expected, = counts[digest]
        actual = row[0]
        totals[expected].update(frames=1, correct_count=int(actual == expected),
                                missing_count=max(0, expected-actual), extra_count=max(0, actual-expected))
    return dict(totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('review', type=Path)
    args = parser.parse_args()
    print(json.dumps(score(args.directory, args.review), indent=2))
