"""Offline bounded RGB contour refinement on masks from the native parcel replay."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from reflected_parcels import SIDE, unpack


def refine(image, frame):
    owners = unpack(frame, 'original')
    output = owners.copy()
    boxes = list(frame['objects'])
    for owner in range(1, len(boxes) + 1):
        ys, xs = np.where(owners == owner)
        if not len(xs):
            continue
        x, y = max(0, xs.min()-5), max(0, ys.min()-5)
        roi = np.s_[y:ys.max()+6, x:xs.max()+6]
        local = owners[roi]
        mask = (local == owner).astype(np.uint8)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        core = cv2.erode(mask, kernel, borderType=cv2.BORDER_CONSTANT, borderValue=0)
        if core.sum() < 5:
            continue
        band = cv2.dilate(mask, kernel)
        labels = np.zeros(mask.shape, np.uint8)
        labels[(band > 0) & (local == 0)] = cv2.GC_PR_BGD
        labels[mask > 0] = cv2.GC_PR_FGD
        labels[core > 0] = cv2.GC_FGD
        if np.count_nonzero(labels == cv2.GC_BGD) < 5:
            continue
        cv2.setRNGSeed(0)
        cv2.grabCut(image[roi], labels, None, np.zeros((1, 65)), np.zeros((1, 65)),
                    2, cv2.GC_INIT_WITH_MASK)
        target = output[roi]
        target[mask > 0] = 0
        target[((labels & 1) > 0) & (target == 0)] = owner
        py, px = np.where(target == owner)
        boxes[owner-1] = [int(x+px.min()), int(y+py.min()),
                          int(px.max()-px.min()+1), int(py.max()-py.min()+1)]
    flat = output.ravel()
    edges = np.r_[0, np.flatnonzero(flat[1:] != flat[:-1])+1, flat.size]
    runs = [[int(a), int(b-a), int(flat[a])] for a,b in zip(edges, edges[1:]) if flat[a]]
    return dict(objects=boxes, maskRuns=runs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('rgb', 'replay', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    frames = np.memmap(args.rgb, dtype=np.uint8, mode='r').reshape(-1, SIDE, SIDE, 3)
    with args.replay.open() as src, args.output.open('x') as out:
        for image, line in zip(frames, src, strict=True):
            print(json.dumps(refine(image, json.loads(line)), separators=(',', ':')), file=out)
