"""Audit person box and skeleton coverage at fixed thresholds on a shop recording."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from ultralytics import YOLO

from backend import mirror_agreement, unmirror_pose
from caviar_single_pass import candidates
from mall_review import SHOP_EXIT, SHOP_EXIT_SHA, assign_centres, references, samples
from tile_review import geom


def score(directory, weights):
    name, annotation, length = SHOP_EXIT
    for filename, digest in SHOP_EXIT_SHA.items():
        if hashlib.sha256((directory / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected file: {filename}')
    net = YOLO(str(weights.resolve(strict=True)))
    if net.task != 'pose':
        raise ValueError('Expected COCO pose weights')
    refs = references(directory / (annotation+'.xml'), name, length)
    totals = defaultdict(lambda: defaultdict(Counter))
    for index, image in samples(directory / (name+'.mpg'), length, refs):
        if index not in refs:
            continue
        rows = refs[index]
        bgr = np.asarray(image)[:, :, ::-1].copy()
        for cutoff in (.10, .30):
            result, = net.predict(bgr, imgsz=1280, conf=cutoff, device='cpu', verbose=False)
            raw, supported, skeletons, verified = [], [], [], []
            if cutoff == .10:
                opposite, = net.predict(bgr[:, ::-1].copy(), imgsz=1280, conf=cutoff,
                                        device='cpu', verbose=False)
                reflected = [unmirror_pose(p, image.width) for _, p in candidates(opposite, image) if p]
            scores = result.boxes.conf.cpu().tolist()
            for confidence, ((l,t,r,b), pose) in zip(scores, candidates(result, image), strict=True):
                centre = ((l+r)/2, (t+b)/2)
                raw.append(centre)
                if pose:
                    supported.append(centre)
                    skeletons.append(geom(pose)[:2])
                    if cutoff == .10 and (confidence >= .30 or any(mirror_agreement(pose, q) for q in reflected)):
                        verified.append(skeletons[-1])
            modes = [('boxes', raw), ('supported_boxes', supported), ('poses', skeletons)]
            if cutoff == .10:
                modes.append(('weak_mirror_check', verified))
            for mode, centres in modes:
                count = totals[cutoff][mode]
                paired = assign_centres(rows, centres)
                for i, row in enumerate(rows):
                    height = row['box'][3] - row['box'][1]
                    band = 'small' if height < 32 else 'larger'
                    count[band+'_references'] += 1
                    count[band+'_matches'] += int(i in paired)
                count['unmatched_occupied' if rows else 'unmatched_empty'] += len(centres)-len(paired)
    return dict(weights_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(), stages=totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('directory','weights'):
        parser.add_argument(key, type=Path)
    print(json.dumps(score(**vars(parser.parse_args())), indent=2))
