"""Measure full-frame mask proposal coverage on the annotated moving conveyor clip."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment
from ultralytics import FastSAM, YOLO


def visible_masks(frame, width, height):
    for polygon in frame['cartons']:
        mask = np.zeros((height, width), np.uint8)
        cv2.fillPoly(mask, [np.asarray(polygon, np.int32).reshape(-1, 2)], 1)
        for blocker in frame['occluders']:
            cv2.fillPoly(mask, [np.asarray(blocker, np.int32).reshape(-1, 2)], 0)
        yield mask.astype(bool)


def compare(proposals, truth):
    overlaps = np.zeros((len(truth), len(proposals)))
    for i, reference in enumerate(truth):
        for j, candidate in enumerate(proposals):
            overlaps[i, j] = (reference & candidate).sum() / (reference | candidate).sum()
    # Maximize the number of distinct matches first, then their combined IoU.
    score = (len(truth) + 1) * (overlaps >= .5) + overlaps
    rows, cols = linear_sum_assignment(score, maximize=True)
    return dict(matched=int((overlaps[rows, cols] >= .5).sum()), cartons=len(truth),
                proposals=len(proposals), best_iou=overlaps.max(axis=1, initial=0).round(3).tolist())


def audit(source, weights, mode):
    root = Path(__file__).parent
    annotation = json.loads((root / 'cartons-visible-outlines.json').read_text())
    expected = json.loads((root / 'parcel-passes.json').read_text())[annotation['source']]['sha256']
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError('Video does not match the annotated recording')
    width, height = annotation['raster']
    labels = annotation['frames']
    filters = rf'fps=50,scale={width}:{height},select=eq(mod(n\,50)\,24)'
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(source), '-vf', filters,
                                    '-frames:v', str(len(labels)), '-pix_fmt', 'bgr24', '-fps_mode',
                                    'passthrough', '-f', 'rawvideo', '-'])
    images = np.frombuffer(data, np.uint8).reshape(len(labels), height, width, 3)
    model = (FastSAM if mode == 'fastsam' else YOLO)(weights)
    options = dict(imgsz=640, conf=.4, iou=.9) if mode == 'fastsam' else dict(imgsz=480, conf=.02, iou=.95)
    report = []
    for image, frame in zip(images, labels, strict=True):
        result, = model.predict(image, retina_masks=True, device='cpu', verbose=False, **options)
        masks = [] if result.masks is None else result.masks.data.cpu().numpy() > .5
        report.append(compare(masks, list(visible_masks(frame, width, height))))
    return dict(mode=mode, weights_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),
                options=options, totals={k: sum(row[k] for row in report)
                                         for k in ('matched', 'cartons', 'proposals')}, frames=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('--mode', required=True, choices=('fastsam', 'parcel'))
    args = parser.parse_args()
    print(json.dumps(audit(args.source, args.weights, args.mode), indent=2))
