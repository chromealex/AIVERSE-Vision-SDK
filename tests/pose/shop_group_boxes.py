"""Measure whether a full-frame person box is available for missed shop-demo poses."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
from ultralytics import YOLO

from mall_review import SHA, assign, assign_centres, references, samples
from metrics import score, summarize
from retail_pose import JOINTS, session
from shop_exit_stages import crop_poses
from tile_review import geom


def overlap(box, reference):
    x, y, r, b = box
    l, t, u, v = reference
    shared = max(0, min(r, u) - max(x, l)) * max(0, min(b, v) - max(y, t))
    return shared / ((r-x)*(b-y) + (u-l)*(v-t) - shared)


def compare(directory, weights, reviews, joint_archive=None):
    clip = 'ShopAssistant1cor'
    source, xml = directory / (clip + '.mpg'), directory / 'csa1gt.xml'
    for path in (source, xml):
        if hashlib.sha256(path.read_bytes()).hexdigest() != SHA[path.name]:
            raise ValueError(f'Unexpected recording or reference: {path.name}')
    refs = references(xml, clip, 1675, all_frames=True)
    net = YOLO(str(weights.resolve(strict=True)))
    if net.task != 'detect' or net.names.get(0) != 'person':
        raise ValueError('Expected COCO person detector weights')
    estimator = session(joint_archive, JOINTS) if joint_archive else None
    report = {}
    for start, review_file in zip((200, 300), reviews, strict=True):
        indices = range(start, start + 100, 2)
        review = json.loads(review_file.read_text())
        if (review['frames'] != len(indices) or review['reference'] != sum(len(refs[i]) for i in indices)
                or review['mirrorAgreement']):
            raise ValueError('Expected default pose report for this excerpt')
        missed = {(x['sourceFrame'], tuple(x['box'])) for x in review['missedAnnotations']}
        official = {(i, tuple(row['box'])) for i in indices for row in refs[i]}
        if len(missed) != review['missed'] or not missed.issubset(official):
            raise ValueError('Missing or inconsistent pose reference boxes')
        totals = Counter()
        missing_shoulders = []
        for i, image in samples(source, 1675, indices):
            if i not in indices:
                continue
            result, = net.predict(np.asarray(image)[:, :, ::-1].copy(), imgsz=640, conf=.30,
                                  classes=[0], device='cpu', verbose=False)
            boxes = result.boxes.xyxy.cpu().tolist()
            pairs = assign_centres(refs[i], [((l+r)/2, (t+b)/2) for l,t,r,b in boxes])
            totals.update(frames=1, boxMatched=len(pairs), boxUnmatched=len(boxes)-len(pairs))
            if estimator is not None:
                poses = [pose for _, pose in crop_poses(result, image, estimator, partial=True) if pose]
                located = assign(refs[i], poses)
                totals.update(cropMatched=len(located), cropUnmatched=len(poses)-len(located))
                if start == 300:
                    background = [dict(box=review['additionalVisualCheck']['sourceBox'])]
                    others = [geom(p)[:2] for k, p in enumerate(poses) if k not in located.values()]
                    background_hits = len(assign_centres(background, others))
                    totals.update(cropBackgroundMatched=background_hits,
                                  cropStillUnmatched=len(others)-background_hits)
                for j, row in enumerate(refs[i]):
                    if (i, tuple(row['box'])) in missed:
                        totals['cropOnPoseMiss'] += int(j in located)
                        points = poses[located[j]] if j in located else {}
                        missing_shoulders.extend(score(row, points, half_pixel=True))
            for j, k in pairs.items():
                reference = refs[i][j]['box']
                if (i, tuple(reference)) in missed:
                    totals['boxOnPoseMiss'] += 1
                    totals['boxOnPoseMissIoU50'] += int(overlap(boxes[k], reference) >= .5)
        if totals['frames'] != len(indices):
            raise ValueError('Incomplete excerpt')
        report[start] = dict(totals, reference=review['reference'], poseMissed=len(missed))
        if estimator is not None:
            report[start]['shouldersOnPoseMiss'] = summarize(missing_shoulders)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('directory', 'weights', 'first_report', 'entry_report'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--joint-archive', type=Path, help='Also score partial RTMPose skeletons inside predicted boxes')
    args = parser.parse_args()
    print(json.dumps(compare(args.directory, args.weights, [args.first_report, args.entry_report], args.joint_archive), indent=2))
