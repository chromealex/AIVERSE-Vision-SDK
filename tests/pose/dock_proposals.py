"""Audit duplicate skeletons from automatic full-frame proposals on the dock stills."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO

from census import HERE, aggregate, classify, still
from tile_review import matching_joints


def infer(model, image, **options):
    bgr = np.asarray(image)[:, :, ::-1].copy()
    return model.predict(bgr, device='cpu', verbose=False, **options)[0]


def predict(detector, estimator, image):
    boxes = infer(detector, image, classes=[0], imgsz=1280, conf=.08).boxes
    poses = []
    for x, y, right, bottom in boxes.xyxy.tolist():
        radius = 1.5 * (bottom - y)
        cx, cy = (x + right) / 2, (y + bottom) / 2
        left, top = int(cx - radius), int(cy - radius)
        region = image.crop((left, top, int(cx + radius), int(cy + radius)))
        candidates = []
        for joints in infer(estimator, region, imgsz=640, conf=.25).keypoints.data.tolist():
            points = {i: (left + px, top + py) for i, (px, py, score) in enumerate(joints)
                      if i >= 5 and score >= .5}
            if len(points) < 4:
                continue
            px, py = np.mean(list(points.values()), axis=0)
            if x <= px <= right and y <= py <= bottom:
                candidates.append(((px - cx)**2 + (py - cy)**2, points))
        if candidates:
            poses.append(min(candidates, key=lambda pair: pair[0])[1])
    return poses


def distinct(poses):
    kept = []
    for pose in sorted(poses, key=len, reverse=True):
        if not any(matching_joints(pose, other) >= max(4, .7 * len(pose)) for other in kept):
            kept.append(pose)
    return kept


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('assets', 'detector', 'estimator'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    detector, estimator = YOLO(args.detector), YOLO(args.estimator)
    frames = []
    for row in json.loads((HERE / 'wide-review.json').read_text()):
        poses = predict(detector, estimator, still(args.assets, row))
        scores = {name: classify(row['people'], row['uncertain'], subset)
                  for name, subset in [('raw', poses), ('filtered', distinct(poses))]}
        frames.append(dict(clip=row['clip'], second=row['second'], **scores))
    video = cv2.VideoCapture(str(args.assets / 'Runtime/empty.mp4'))
    empty = []
    try:
        while True:
            ok, frame = video.read()
            if not ok:
                break
            poses = predict(detector, estimator, Image.fromarray(frame[:, :, ::-1]))
            empty.append([len(poses), len(distinct(poses))])
    finally:
        video.release()
    if len(empty) != 18:
        raise ValueError(f'Expected 18 empty control frames, decoded {len(empty)}')
    totals = {name: aggregate([row[name] for row in frames]) for name in ('raw', 'filtered')}
    print(json.dumps(dict(frames=frames, totals=totals, empty=empty), indent=2))


if __name__ == '__main__':
    main()
