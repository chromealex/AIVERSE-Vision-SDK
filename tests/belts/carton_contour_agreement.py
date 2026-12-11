"""Offline agreement between carton boxes, instance masks and RGB foreground boundaries."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path

import cv2
import numpy as np

SIDE = 304


def raster(runs):
    mask = np.zeros(SIDE * SIDE, bool)
    for start, length in zip(runs[::2], runs[1::2], strict=True):
        mask[start:start+length] = True
    return mask.reshape(SIDE, SIDE)


def support(box, proposals):
    best, overlap = None, .65
    for p in proposals:
        if p['score'] < .80:
            continue
        coords = np.array(p['xyxy'])
        common = np.maximum(0, np.minimum(coords[2:], box[2:]) - np.maximum(coords[:2], box[:2])).prod()
        union = (coords[2:] - coords[:2]).prod() + (box[2:] - box[:2]).prod() - common
        if union > 0 and common / union >= overlap:
            best, overlap = coords, common / union
    return best


def foreground(rgb, box):
    left, top = np.clip(np.floor(box[:2]).astype(int), 0, SIDE)
    right, bottom = np.clip(np.ceil(box[2:]).astype(int), 0, SIDE)
    w, h = right-left, bottom-top
    if min(w,h) < 3:
        return None
    margin = max(4, int(max(w,h)*.15))
    x, y = max(0,left-margin), max(0,top-margin)
    patch = rgb[y:min(SIDE,bottom+margin), x:min(SIDE,right+margin)]
    if patch.shape[0]*patch.shape[1] - w*h < 5:
        return None
    labels = np.zeros(patch.shape[:2], np.uint8)
    cv2.setRNGSeed(0)
    cv2.grabCut(patch, labels, (left-x,top-y,w,h), np.zeros((1,65)), np.zeros((1,65)),
                2, cv2.GC_INIT_WITH_RECT)
    result = np.zeros((SIDE,SIDE),bool)
    result[y:y+patch.shape[0],x:x+patch.shape[1]] = labels % 2 == 1
    return result


def compare(rgb, baseline, candidates, proposals):
    occupied = np.zeros((SIDE,SIDE),bool)
    for runs in baseline:
        occupied |= raster(runs)
    supported, verified = baseline.copy(), baseline.copy()
    for runs in candidates:
        mask = raster(runs)
        ys,xs = np.nonzero(mask)
        if not len(xs) or (occupied & mask).any():
            continue
        box = support(np.array([xs.min(),ys.min(),xs.max()+1,ys.max()+1]), proposals)
        if box is None:
            continue
        supported.append(runs)
        contour = foreground(rgb,box)
        if contour is not None and (mask & contour).sum() >= .75*(mask | contour).sum():
            verified.append(runs)
    return supported, verified


def run(args):
    names = json.loads((args.dataset/'names.json').read_text())
    frames = np.memmap(args.dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),SIDE,SIDE,3)
    args.output.mkdir(exist_ok=False)
    with ExitStack() as stack:
        inputs = [stack.enter_context(path.open()) for path in (args.baseline, args.masks, args.boxes)]
        modes = ['supported', 'verified']
        if args.trace:
            inputs.append(stack.enter_context(args.trace.open()))
            modes.append('texture')
        outputs = [stack.enter_context((args.output / (mode + '.jsonl')).open('w')) for mode in modes]
        for i, (name, *rows) in enumerate(zip(names, *inputs, strict=True)):
            original, instances, detections = map(json.loads, rows[:3])
            if any(row['image'] != name for row in (original, instances, detections)):
                raise ValueError('Inputs differ in frame order')
            supported, verified = compare(frames[i], original['runs'], instances['runs'], detections['proposals'])
            results = [supported, verified]
            if args.trace:
                accepted = json.loads(rows[3])['acceptedFrame']
                if type(accepted) is not bool:
                    raise ValueError('Expected boolean acceptedFrame in native trace')
                results.append(verified if accepted else original['runs'])
            for out, runs in zip(outputs, results, strict=True):
                out.write(json.dumps(dict(image=name, runs=runs), separators=(',', ':')) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('dataset','baseline','masks','boxes','output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--trace', type=Path, help='parcel_proposal_trace output for the same ordered RGB frames')
    run(parser.parse_args())
