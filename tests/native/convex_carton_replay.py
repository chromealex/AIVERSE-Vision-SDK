"""Measure filling concavities of visible carton masks on named 304-square replays."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def fill_cartons(runs):
    side = 304
    owner = np.zeros((side, side), np.int32)
    claims = np.zeros_like(owner)
    for index, mask in enumerate(runs, 1):
        for start, length in zip(mask[::2], mask[1::2], strict=True):
            owner.flat[start:start + length] = index
    for index in range(1, len(runs) + 1):
        ys, xs = np.where(owner == index)
        if len(xs) < 3:
            continue
        hull = cv2.convexHull(np.column_stack((xs, ys)).astype(np.int32))
        inside = np.zeros(owner.shape, np.uint8)
        cv2.fillConvexPoly(inside, hull, 1)
        vacant = (inside != 0) & (owner == 0)
        claims[vacant] = np.where(claims[vacant] == 0, index, -1)
    owner[claims > 0] = claims[claims > 0]
    masks = [[] for _ in runs]
    for y, row in enumerate(owner):
        breaks = np.r_[0, np.flatnonzero(row[1:] != row[:-1]) + 1, side]
        for left, right in zip(breaks, breaks[1:]):
            if row[left]:
                masks[row[left]-1].extend((int(y*side + left), int(right-left)))
    return masks


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.source.open() as source, args.output.open('x') as out:
        for line in source:
            row = json.loads(line)
            print(json.dumps(dict(image=row['image'], runs=fill_cartons(row['runs']))), file=out)
