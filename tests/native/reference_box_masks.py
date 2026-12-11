"""Measure contour quality conditional on the true visible box being supplied."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

BELTS = Path(__file__).resolve().parents[1] / 'belts'
sys.path.insert(0, str(BELTS))
from carton_video_resolution import decode
from carton_visible_mask_audit import visible_masks


def moving_cartons(video):
    annotations = json.loads((BELTS / 'cartons-visible-outlines.json').read_text())
    known = json.loads((BELTS / 'parcel-passes.json').read_text())[annotations['source']]['sha256']
    if hashlib.sha256(video.read_bytes()).hexdigest() != known:
        raise ValueError('Wrong source for moving-carton annotations')
    size = annotations['raster']
    frames = decode(video, size, len(annotations['frames']))
    for frame, row in zip(frames, annotations['frames'], strict=True):
        rgb = cv2.resize(frame, (304, 304), interpolation=cv2.INTER_AREA)[:, :, ::-1]
        yield rgb, list(visible_masks(row, *size))


def replay(directory):
    names = json.loads((directory / 'names.json').read_text())
    labels = json.loads((directory / 'polygons.json').read_text())
    frames = np.memmap(directory / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    seen = set()
    for name, rgb, polygons in zip(names, frames, labels, strict=True):
        group = name.split('.rf.')[0]
        if group in seen:
            continue
        seen.add(group)
        refs = []
        for polygon in polygons:
            ref = np.zeros((304, 304), np.uint8)
            cv2.fillPoly(ref, [np.rint(polygon).astype(np.int32).reshape(-1, 2)], 1)
            refs.append(ref.astype(bool))
        yield rgb, refs


def native_masks(binary, rgb, boxes):
    coords = ''.join('%d %d %d %d\n' % b for b in boxes).encode()
    raw = subprocess.check_output([binary], input=rgb.tobytes() + coords)
    return np.frombuffer(raw, np.uint8).reshape(len(boxes), 304, 304)


def score(binary, examples):
    ious = {'rectangle': [], 'native_contour': []}
    count = 0
    for rgb, refs in examples:
        count += 1
        boxes = []
        for ref in refs:
            scaled = cv2.resize(ref.astype(np.uint8), (304, 304), interpolation=cv2.INTER_NEAREST_EXACT)
            box = cv2.boundingRect(scaled)
            if not all(box[2:]):
                raise ValueError('Reference disappeared on the native raster')
            boxes.append(box)
        masks = native_masks(binary, rgb, boxes)
        for ref, (x, y, w, h), contour in zip(refs, boxes, masks, strict=True):
            rect = np.zeros((304, 304), np.uint8)
            rect[y:y+h, x:x+w] = 1
            for key, mask in [('rectangle', rect), ('native_contour', contour)]:
                restored = cv2.resize(mask, ref.shape[::-1], interpolation=cv2.INTER_NEAREST_EXACT).astype(bool)
                ious[key].append(np.count_nonzero(ref & restored) / np.count_nonzero(ref | restored))
    result = dict(frames=count, objects=len(ious['rectangle']))
    for key, values in ious.items():
        scores = np.asarray(values)
        result[key] = dict(mean_iou=round(float(scores.mean()), 4),
                           above_50=int((scores >= .5).sum()), above_75=int((scores >= .75).sum()))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('binary', 'moving_video', 'sorting_replay', 'package_replay'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    datasets = dict(moving_cartons=moving_cartons(args.moving_video),
                    sorting=replay(args.sorting_replay), package_seg=replay(args.package_replay))
    print(json.dumps({key: score(args.binary.resolve(), rows) for key, rows in datasets.items()}, indent=2))
