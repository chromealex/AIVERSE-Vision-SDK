"""Audit offline shop and dock pose coverage using two full-frame detector resolutions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from time import perf_counter

import cv2
from PIL import Image
from ultralytics import YOLO

from evaluate import associate
from metrics import score, summarize
from retail_pose import JOINTS, session
from shop_exit_stages import crop_poses
from tile_review import matched_boxes

HERE = Path(__file__).resolve().parent


def compare(videos, weights, archive):
    sources = json.loads((HERE/'five-scene-regression/results.json').read_text())['sources']
    manual = json.loads((HERE/'video/pose-reference.json').read_text())
    landmarks = json.loads((HERE/'reference.json').read_text())
    model = YOLO(str(weights.resolve(strict=True)))
    if model.task != 'detect' or model.names.get(0) != 'person':
        raise ValueError('Expected COCO person detector')
    estimator = session(archive, JOINTS)
    reports = {}
    for key, source in sources.items():
        path = videos / (key + '.mp4')
        if hashlib.sha256(path.read_bytes()).hexdigest() != source['inputSHA256']:
            raise ValueError(f'Expected the supplemental {key} clip')
        cap = cv2.VideoCapture(str(path))
        counts = {size: Counter() for size in (640, 1280)}
        changes = Counter()
        errors = {size: [] for size in counts}
        try:
            for index in range(source['frames']):
                ok, bgr = cap.read()
                if not ok:
                    raise ValueError(f'Missing frame {index} of {key}')
                joint_rows = [r for r in landmarks if r['clip'] == key and r['frame'] == index and r['points']]
                box_frame = str(index) in manual[key] or key == 'empty'
                if not (box_frame or joint_rows):
                    continue
                labels = manual[key].get(str(index), [])
                frame = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
                matched = {}
                for size, summary in counts.items():
                    start = perf_counter()
                    result, = model.predict(bgr, imgsz=size, conf=.30, classes=[0], device='cpu', verbose=False)
                    boxes = result.boxes.xyxy.tolist()
                    poses = [p for _, p in crop_poses(result, frame, estimator, partial=True) if p]
                    elapsed = perf_counter() - start
                    for row, pose in zip(joint_rows, associate(joint_rows, poses), strict=True):
                        errors[size].extend(score(row, pose))
                    if not box_frame:
                        continue
                    centres = [{0: ((l+r)/2, (t+b)/2)} for l,t,r,b in boxes]
                    matched[size] = set(matched_boxes(poses, labels))
                    summary.update(frames=1, reference=len(labels), boxes=len(boxes),
                                   boxesMatched=len(matched_boxes(centres, labels)), poses=len(poses),
                                   posesMatched=len(matched[size]), modelSeconds=elapsed)
                if box_frame:
                    changes.update(gained=len(matched[1280]-matched[640]), lost=len(matched[640]-matched[1280]))
            if cap.read()[0]:
                raise ValueError(f'Unexpected extra frames in {key}')
        finally:
            cap.release()
        reports[key] = dict(bySize=counts, matchedLabelChanges=changes,
                            joints={size: summarize(values) for size, values in errors.items()})
    return dict(detectorSHA256=hashlib.sha256(weights.read_bytes()).hexdigest(), scenes=reports)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('videos', 'weights', 'archive'):
        parser.add_argument(key, type=Path)
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2))
