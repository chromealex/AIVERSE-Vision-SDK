"""Compare carton appearance filters on a fixed LSCD validation sample."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import FastSAM

from moving_carton_masks import score, segment
from parcel_shape_verifier import scorer


def evaluate(sample, weights, checkpoints):
    rows = json.loads((sample/'cartons.json').read_text())
    names = json.loads((sample/'names.json').read_text())
    if names != [row['file_name'] for row in rows] or len(rows) != 40:
        raise ValueError('Expected an aligned 40-image LSCD validation sample')
    images = np.memmap(sample/'test.rgb', mode='r', dtype=np.uint8).reshape(len(rows),304,304,3)
    sam = FastSAM(str(weights))
    heads = {str(path):scorer(path) for path in checkpoints}
    totals = {name:[0,0] for name in ['raw', *heads]}
    references = 0
    for rgb, row in zip(images, rows, strict=True):
        image = cv2.resize(rgb, (360,202), interpolation=cv2.INTER_AREA)
        labels = []
        for parts in row['instances']:
            xy = np.concatenate([np.asarray(p).reshape(-1,2) for p in parts])
            xy = xy * [360/row['width'], 202/row['height']]
            left, top = xy.min(0)
            w, h = xy.max(0) - xy.min(0)
            labels.append((left,top,w,h))
        references += len(labels)
        boxes, masks = [], []
        for mask, box in segment(sam, np.ascontiguousarray(image[..., ::-1])):
            boxes.append(box)
            masks.append(mask.astype(np.uint8))
        variants = {'raw':boxes}
        for name, classify in heads.items():
            vectors = [classify.features(image, mask) for mask in masks]
            probabilities = classify(vectors) if vectors else []
            variants[name] = [box for box,p in zip(boxes, probabilities, strict=True) if p >= .5]
        for name, candidates in variants.items():
            hits, extra = score(candidates, labels)
            totals[name][0] += hits
            totals[name][1] += extra
    print(json.dumps(dict(references=references, matches_and_unmatched=totals)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sample', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('checkpoints', nargs='+', type=Path)
    evaluate(**vars(parser.parse_args()))
