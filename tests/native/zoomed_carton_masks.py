"""Audit low-resolution native box proposals, with a second view and an optional crop verifier."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from reference_box_masks import moving_cartons, native_masks, replay
import cv2
import numpy as np
import torch
from ultralytics import YOLO
from carton_masked_crops import crop_selector
from carton_support_controls import control_images
from carton_visible_mask_audit import compare


def detect(binary, rgb, size):
    offset = (304 - size) // 2
    reduced = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA)
    padded = cv2.copyMakeBorder(reduced, offset, offset, offset, offset, cv2.BORDER_REPLICATE)
    trace = json.loads(subprocess.check_output([binary, '--weak'], input=padded.tobytes()))
    boxes = []
    for x, y, w, h in trace['proposals']:
        edges = (np.array([x, y, x+w, y+h]) - offset) * (304 / size)
        left, top, right, bottom = np.rint(edges.clip(0, 304)).astype(int)
        if right > left and bottom > top:
            boxes.append((left, top, right-left, bottom-top))
    return boxes


def box_iou(a, b):
    x, y, w, h = a
    u, v, s, t = b
    common = max(0, min(x+w, u+s) - max(x, u)) * max(0, min(y+h, v+t) - max(y, v))
    return common / (w*h + s*t - common)


def baseline_masks(binary, rgb):
    reply = json.loads(subprocess.check_output([binary], input=rgb.tobytes()))
    owners = np.zeros(304 * 304, np.uint16)
    for start, length, owner in reply['maskRuns']:
        owners[start:start+length] = owner
    return [owners.reshape(304, 304) == i+1 for i in range(len(reply['objects']))]


def evaluate(args, dataset, classify):
    totals = {}
    for rgb, refs in dataset:
        boxes = detect(args.trace, rgb, 112)
        support = detect(args.trace, rgb, 152) if boxes else []
        masks = list(native_masks(args.masker, rgb, boxes).astype(bool))
        supported = [mask for box, mask in zip(boxes, masks, strict=True)
                     if any(box_iou(box, other) >= .5 for other in support)]
        classified = classify(np.ascontiguousarray(rgb[:, :, ::-1]), masks)
        accepted = {id(mask) for mask in classified}
        both = [m for m in supported if id(m) in accepted]
        baseline = baseline_masks(args.standard, rgb)
        occupied = np.zeros((304, 304), bool)
        for mask in baseline:
            occupied |= mask
        combined = list(baseline)
        for mask in both:
            free = mask & ~occupied
            if free.any() and free.sum() >= .8 * mask.sum():
                combined.append(free)
                occupied |= free
        for name, result in [('raw', masks), ('second_view', supported), ('crop', classified),
                             ('both', both), ('baseline', baseline), ('combined', combined)]:
            if refs:
                size = refs[0].shape[::-1]
                result = [cv2.resize(m.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST_EXACT).astype(bool)
                          for m in result]
            row = compare(result, refs, touching=True)
            total = totals.setdefault(name, Counter())
            total.update(frames=1, references=len(refs), matched=row['matched'], false_masks=len(result)-row['matched'],
                         both_matched=row['both_matched'], touching_pairs=row['touching_pairs'])
    return totals


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('trace', 'masker', 'standard', 'backbone', 'head', 'moving', 'sorting', 'packages', 'controls'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(3)
    head = torch.load(args.head, map_location='cpu', weights_only=True)
    if head.get('negative_source'):
        parser.error('Use a head trained independently of the control recordings')
    classify = crop_selector(YOLO(args.backbone).model.cpu().eval(), head)
    rows = dict(moving=moving_cartons(args.moving), sorting=replay(args.sorting), packages=replay(args.packages),
                controls=((bgr[:, :, ::-1], []) for _, bgr in control_images(args.controls)))
    print(json.dumps({key: evaluate(args, dataset, classify) for key, dataset in rows.items()}, indent=2))
