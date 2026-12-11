"""Refine confirmed neighboring carton contours inside two resolutions' union."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def owners(runs):
    output = np.zeros((304, 304), np.int32)
    for index, mask in enumerate(runs, 1):
        for start, length in zip(mask[::2], mask[1::2], strict=True):
            output.flat[start:start + length] = index
    return output


def encode(mask):
    result = []
    for y in np.flatnonzero(mask.any(axis=1)):
        edges = np.flatnonzero(np.diff(mask[y].astype(np.int8), prepend=0, append=0))
        for left, right in edges.reshape(-1, 2):
            result.extend((int(y*304 + left), int(right-left)))
    return result


def refine(image, original, confirmed, witness):
    if confirmed[:len(original)] != original:
        raise ValueError('Native masks changed')
    if len(confirmed) == len(original):
        return original
    occupied, other = owners(confirmed), owners(witness)
    result = original.copy()
    for i in range(len(original), len(confirmed)):
        candidate = occupied == i+1
        ids, counts = np.unique(other[candidate], return_counts=True)
        for label, count in zip(ids, counts):
            if not label:
                continue
            support = other == label
            if count >= .65 * np.count_nonzero(candidate | support):
                break
        else:
            raise ValueError('Missing cross-resolution witness')
        band = candidate | (support & (occupied == 0))
        core = candidate & support
        ys, xs = np.where(band)
        roi = np.s_[max(0,ys.min()-2):ys.max()+3, max(0,xs.min()-2):xs.max()+3]
        seeds = np.zeros(core[roi].shape, np.uint8)
        seeds[band[roi]] = cv2.GC_PR_BGD
        seeds[candidate[roi]] = cv2.GC_PR_FGD
        seeds[core[roi]] = cv2.GC_FGD
        if core.sum() < 5 or np.count_nonzero(seeds == cv2.GC_BGD) < 5:
            result.append(confirmed[i])
            continue
        cv2.setRNGSeed(0)
        cv2.grabCut(image[roi], seeds, None, np.zeros((1,65)), np.zeros((1,65)),
                    2, cv2.GC_INIT_WITH_MASK)
        mask = np.zeros_like(core)
        mask[roi] = (seeds & 1) != 0
        result.append(encode(mask))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('rgb', 'baseline', 'confirmed', 'witness', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    frames = np.memmap(args.rgb, dtype=np.uint8, mode='r').reshape(-1,304,304,3)
    with args.baseline.open() as base, args.confirmed.open() as checked, args.witness.open() as witness, args.output.open('x') as out:
        for image, a, b, c in zip(frames, base, checked, witness, strict=True):
            native, selected, higher = map(json.loads, (a,b,c))
            if not native['image'] == selected['image'] == higher['image']:
                raise ValueError('Misaligned frames')
            runs = refine(image, native['runs'], selected['runs'], higher['runs'])
            print(json.dumps(dict(image=native['image'], runs=runs)), file=out)
