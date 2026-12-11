"""Score joints used for the rendered shop review and verify the actual exported video."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import tempfile
from statistics import mean
from unittest.mock import patch

import process_video
from census import classify, aggregate
from evaluate import associate, read_checked
from metrics import JOINTS, score, summarize


def run(root, review, output):
    read_checked(root)
    expected = json.loads(review.read_text())
    rows = defaultdict(list)
    for row in json.loads(Path(__file__).with_name('reference.json').read_text()):
        if row['clip'] == 'shop':
            rows[row['frame']].append(row)
    census = {row['frame']: row for row in json.loads(Path(__file__).with_name('census.json').read_text())
              if row['clip'] == 'shop'}
    figures = []
    width, height = 720, 1280  # Pinned source and annotation dimensions.
    scale = min(expected['width'] / width, expected['height'] / height)
    dx = (expected['width'] - scale * width) / 2
    dy = (expected['height'] - scale * height) / 2
    renderer = process_video.render
    pairs = []
    index = 0

    def audit(canvas, poses, **options):
        nonlocal index
        if index in rows or index in census:
            projected = [{j: ((x-dx)/scale, (y-dy)/scale) for j, (x, y) in pose.items()}
                         for pose in poses]
            if index in census:
                entry = census[index]
                counts = classify(entry['people'], entry['uncertain'], projected)
                centers = [(mean(x for x, _ in pose.values()), mean(y for _, y in pose.values()))
                           for pose in projected]
                # Overlapping annotations can compete for one candidate. Record only
                # boxes containing no center as individually unambiguous misses.
                empty_boxes = [box for box in entry['people'] if not any(
                    box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in centers)]
                figures.append(dict(frame=index, counts=counts, empty_boxes=empty_boxes))
            annotations = rows.get(index, [])
            for ref, pose in zip(annotations, associate(annotations, projected), strict=True):
                pairs.extend(score(ref, pose))
        index += 1
        return renderer(canvas, poses, **options)

    with tempfile.TemporaryDirectory() as tmp, patch.object(process_video, 'render', audit):
        dest = Path(tmp) / review.name
        process_video.process(root / 'Runtime/shop.mp4', root / 'Runtime', dest)
        reproduced = json.loads(dest.read_text())
        if reproduced != expected:
            raise ValueError('Replayed review differs from supplied video or frame report')
    if not rows or max(rows) >= index or len(figures) != len(census):
        raise ValueError('Missing reference frames')
    report = dict(review_sha256=expected['sha256'], frames=index, annotated_frames=len(rows),
                  census=aggregate([f['counts'] for f in figures]), census_frames=figures,
                  annotated_poses=sum(map(len, rows.values())), all=summarize(pairs),
                  joints={j: summarize([p for p in pairs if p[0] == j]) for j in JOINTS})
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('root', 'review', 'output'):
        parser.add_argument(argument, type=Path)
    run(**vars(parser.parse_args()))
