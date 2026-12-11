"""Measure best returned box IoU per annotated parcel, before pixel ownership."""
import argparse
import json
from pathlib import Path

import numpy as np

from parcel_instance_masks import load_model


def best_box_overlap(boxes, polygon):
    points = np.asarray(polygon).reshape(-1, 2)
    lo, hi = points.min(axis=0), points.max(axis=0)
    shared = np.maximum(0, np.minimum(boxes[:, 2:], hi) - np.maximum(boxes[:, :2], lo)).prod(axis=1)
    areas = (boxes[:, 2:] - boxes[:, :2]).prod(axis=1)
    return float((shared / ((hi - lo).prod() + areas - shared)).max(initial=0))


def audit(weights, dataset, confidence):
    model = load_model(weights)
    names = json.loads((dataset / 'names.json').read_text())
    polygons = json.loads((dataset / 'polygons.json').read_text())
    images = np.memmap(dataset / 'test.rgb', mode='r', dtype=np.uint8).reshape(-1, 304, 304, 3)
    for name, image, labels in zip(names, images, polygons, strict=True):
        result = model.predict(np.ascontiguousarray(image[:, :, ::-1]), device='cpu',
                               imgsz=640, conf=confidence, retina_masks=True, verbose=False)[0]
        boxes = result.boxes.xyxy.cpu().numpy()
        print(json.dumps(dict(image=name, returnedBoxes=len(boxes),
                              bestBoxIoU=[best_box_overlap(boxes, polygon) for polygon in labels])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--confidence', type=float, default=.01)
    args = parser.parse_args()
    audit(args.weights, args.dataset, args.confidence)
