"""Offline aggregate check of a single-pass COCO pose checkpoint on CAVIAR."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from ultralytics import YOLO

from caviar_shoulders import ADDITIONAL_CLIP, ADDITIONAL_SHA
from mall_review import SHOP_EXIT, SHOP_EXIT_SHA, CLIPS, ENTRANCE, ENTRANCE_SHA, SHA, assign, references, samples
from overlay import links


def predict_poses(model, image, image_size=640):
    rgb = np.asarray(image)
    result, = model.predict(rgb[:, :, ::-1].copy(), imgsz=image_size, conf=.30, device='cpu', verbose=False)
    poses = []
    for joints in result.keypoints.data.cpu().numpy():
        pose = {j: (float(x), float(y)) for j, (x, y, confidence) in enumerate(joints)
                if j >= 5 and confidence >= .55 and 0 <= x < image.width and 0 <= y < image.height}
        if len(pose) >= 4 and sum(a in pose and b in pose for a, b in links) >= 3:
            poses.append(pose)
    return poses


def score_clip(model, directory, clip, image_size=640):
    name, annotation, length = clip
    refs = references(directory / (annotation+'.xml'), name, length)
    counts = defaultdict(Counter)
    started = time.monotonic()
    for i, image in samples(directory / (name+'.mpg'), length, refs):
        if i not in refs:
            continue
        poses = predict_poses(model, image, image_size)
        matched = len(assign(refs[i], poses))
        group = 'multiple' if len(refs[i]) >= 2 else 'single' if refs[i] else 'empty'
        counts[group].update(frames=1, references=len(refs[i]), matched=matched,
                             missed=len(refs[i])-matched, unmatched=len(poses)-matched,
                             complete=int(matched == len(refs[i]) == len(poses)))
    assert sum(c['frames'] for c in counts.values()) == len(refs)
    return dict(coverage=counts, elapsed_seconds=round(time.monotonic()-started, 3))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('--image-size', type=int, default=640)
    parser.add_argument('--shop-exit', action='store_true', help='Score the separate shop exit recording')
    args = parser.parse_args()
    checksums = {**SHA, **ENTRANCE_SHA, **ADDITIONAL_SHA}
    clips = [CLIPS[1], CLIPS[2], ENTRANCE[0], ADDITIONAL_CLIP]
    if args.shop_exit:
        clips, checksums = [SHOP_EXIT], SHOP_EXIT_SHA
    for name, annotation, _ in clips:
        for filename in (name+'.mpg', annotation+'.xml'):
            if hashlib.sha256((args.data / filename).read_bytes()).hexdigest() != checksums[filename]:
                raise ValueError('Unexpected input '+filename)
    digest = hashlib.sha256(args.weights.read_bytes()).hexdigest()
    model = YOLO(str(args.weights))
    if model.task != 'pose':
        raise ValueError('Expected COCO pose weights')
    print(json.dumps({'weights_sha256':digest, 'sequences':{
        clip[0]:score_clip(model, args.data, clip, args.image_size) for clip in clips}}, indent=2))
