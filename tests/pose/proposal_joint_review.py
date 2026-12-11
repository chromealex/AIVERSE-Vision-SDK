"""Audit duplicate removal on the fixed COCO retail sample using visible joints."""
import argparse
from collections import Counter, defaultdict
import json
from math import ceil, dist
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment

from coco_retail import IMAGES
from dock_proposals import YOLO, distinct, predict


def pair_people(rows, poses):
    hits = np.zeros((len(rows), len(poses)), dtype=int)
    for i, (height, visible) in enumerate(rows):
        for j, pose in enumerate(poses):
            correct = sum(k in pose and dist(point, pose[k]) <= .1 * height
                          for k, point in visible.items())
            if correct >= max(2, ceil(len(visible) / 2)):
                hits[i, j] = correct
    # Prefer an additional distinct person over any possible gain in joint count.
    bonus = 1 + sum(len(visible) for _, visible in rows)
    refs, predictions = linear_sum_assignment(hits + bonus * (hits > 0), maximize=True)
    return {int(i): int(hits[i, j]) for i, j in zip(refs, predictions) if hits[i, j]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('images', 'annotations', 'detector', 'estimator'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with ZipFile(args.annotations) as archive:
        labels = json.loads(archive.read('annotations/person_keypoints_val2017.json'))
    rows = defaultdict(list)
    for item in labels['annotations']:
        if item['image_id'] not in IMAGES or item['iscrowd'] or item['category_id'] != 1:
            continue
        coords = item['keypoints']
        visible = {k: coords[3*k:3*k+2] for k in range(5, 17) if coords[3*k+2] == 2}
        if len(visible) >= 2:
            rows[item['image_id']].append((item['bbox'][3], visible))
    detector, estimator = YOLO(args.detector), YOLO(args.estimator)
    totals = defaultdict(Counter)
    changes = {}
    for image_id in IMAGES:
        with Image.open(args.images / f'{image_id:012}.jpg') as image:
            raw = predict(detector, estimator, image.convert('RGB'))
        matched = {}
        for mode, poses in [('raw', raw), ('filtered', distinct(raw))]:
            paired = pair_people(rows[image_id], poses)
            matched[mode] = set(paired)
            totals[mode].update(eligible=len(rows[image_id]), matched=len(paired),
                                predicted=len(poses), pairedHits=sum(paired.values()))
        lost = matched['raw'] - matched['filtered']
        gained = matched['filtered'] - matched['raw']
        if lost or gained:
            changes[image_id] = dict(lost=len(lost), gained=len(gained))
    print(json.dumps(dict(totals=totals, changes=changes), indent=2))


if __name__ == '__main__':
    main()
