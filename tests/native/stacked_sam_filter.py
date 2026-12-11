"""Compare carton appearance filters on a fixed LSCD validation sample."""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from ultralytics import FastSAM

from moving_carton_masks import score, segment, local_contrast
from parcel_shape_verifier import scorer


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'belts'))
from parcel_instance_masks import encode_instances


def evaluate(sample, weights, checkpoints, export=None, package=False, image_size=640, square=False, clahe=False):
    if export and len(checkpoints) != 1:
        raise ValueError('Mask export requires exactly one classifier')
    replay = []
    names = json.loads((sample/'names.json').read_text())
    if package:
        polygons = json.loads((sample/'polygons.json').read_text())
        if not names or not all(n.startswith(('images/val/', 'images/test/')) for n in names):
            raise ValueError('Expected held-out Package-Seg images')
        rows = [dict(file_name=name, width=304, height=304, instances=[[p] for p in parts])
                for name, parts in zip(names, polygons, strict=True)]
    else:
        rows = json.loads((sample/'cartons.json').read_text())
        if names != [row['file_name'] for row in rows] or len(rows) != 40:
            raise ValueError('Expected an aligned 40-image LSCD validation sample')
    images = np.memmap(sample/'test.rgb', mode='r', dtype=np.uint8).reshape(len(rows),304,304,3)
    sam = FastSAM(str(weights))
    heads = {str(path):scorer(path, sam) for path in checkpoints}
    totals = {name:[0,0] for name in ['raw', *heads]}
    references = 0
    for rgb, row in zip(images, rows, strict=True):
        image = rgb if square else cv2.resize(rgb, (360,202), interpolation=cv2.INTER_AREA)
        bgr = np.ascontiguousarray(image[..., ::-1])
        if clahe:
            bgr = local_contrast(bgr)
            image = bgr[..., ::-1]
        height, width = image.shape[:2]
        labels = []
        for parts in row['instances']:
            xy = np.concatenate([np.asarray(p).reshape(-1,2) for p in parts])
            xy = xy * [width/row['width'], height/row['height']]
            left, top = xy.min(0)
            w, h = xy.max(0) - xy.min(0)
            labels.append((left,top,w,h))
        references += len(labels)
        boxes, masks = [], []
        for mask, box in segment(sam, bgr, image_size):
            boxes.append(box)
            masks.append(mask.astype(np.uint8))
        variants = {'raw':boxes}
        for name, classify in heads.items():
            vectors = [classify.features(image, mask) for mask in masks]
            probabilities = classify(vectors) if vectors else []
            selected = [i for i,p in enumerate(probabilities) if p >= .5]
            variants[name] = [boxes[i] for i in selected]
            if export:
                projected = [cv2.resize(masks[i], (304,304), interpolation=cv2.INTER_NEAREST_EXACT)
                             for i in selected]
                runs = encode_instances(np.stack(projected).astype(bool), np.asarray(probabilities)[selected]) if selected else []
                replay.append(dict(image=row['file_name'], runs=runs))
        for name, candidates in variants.items():
            hits, extra = score(candidates, labels)
            totals[name][0] += hits
            totals[name][1] += extra
    if export:
        with export.open('x') as out:
            for frame in replay:
                print(json.dumps(frame), file=out)
    print(json.dumps(dict(references=references, matches_and_unmatched=totals)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sample', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('checkpoints', nargs='+', type=Path)
    parser.add_argument('--image-size', type=int, choices=(640,960), default=640)
    parser.add_argument('--clahe', action='store_true', help='Apply local luminance equalization before segmentation')
    parser.add_argument('--square', action='store_true', help='Keep the prepared 304-square raster')
    parser.add_argument('--package', action='store_true', help='Use a prepared Package-Seg validation or test split')
    parser.add_argument('--export', type=Path, help='Write disjoint instance masks for stacked-carton-score.cjs')
    evaluate(**vars(parser.parse_args()))
