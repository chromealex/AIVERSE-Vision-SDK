"""Count accepted parcel masks on a replay annotated as parcel-free."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from ultralytics import FastSAM, YOLO

from carton_visible_mask_audit import supported_masks


def control_images(replay):
    names = json.loads((replay / 'names.json').read_text())
    polygons = json.loads((replay / 'polygons.json').read_text())
    if not names or len(polygons) != len(names) or any(row != [] for row in polygons):
        raise ValueError('Expected empty parcel annotations for every frame')
    images = np.memmap(replay / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    for name, rgb in zip(names, images, strict=True):
        source, sep, timestamp = name.rpartition('@')
        if not (source and sep and timestamp):
            raise ValueError('Expected a source and timestamp for each image')
        yield source, np.ascontiguousarray(rgb[:, :, ::-1])


def evaluate(replay, weights, support=None, crop_filter=None, *, exclude=None):
    model = FastSAM(weights)
    detector = YOLO(support) if support else None
    if detector is None and crop_filter is None:
        raise ValueError('Expected a mask selector')
    counts = {}
    for source, image in control_images(replay):
        if source == exclude:
            continue
        totals = counts.setdefault(source, Counter(frames=0, false_masks=0, frames_with_false_masks=0))
        result, = model.predict(image, imgsz=640, conf=.4, iou=.9, retina_masks=True,
                                device='cpu', verbose=False)
        masks = [] if result.masks is None else result.masks.data.cpu().numpy() > .5
        if crop_filter is not None:
            masks = crop_filter(image, masks)
        if detector is not None:
            masks = supported_masks(image, masks, detector)
        false_masks = len(masks)
        totals.update(frames=1, false_masks=false_masks, frames_with_false_masks=int(false_masks > 0))
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('replay', 'weights', 'support'):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.replay, args.weights, args.support), indent=2))
