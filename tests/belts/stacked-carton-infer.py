"""Run a local single-class segmentation checkpoint on entire LSCD frames."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from parcel_instance_masks import encode_instances, load_model


def predict(model, view, size, confidence):
    result = model.predict(np.ascontiguousarray(view[:, :, ::-1]), imgsz=size,
                           conf=confidence, retina_masks=True, device='cpu', verbose=False)[0]
    scores = result.boxes.conf.cpu().numpy()
    if not len(scores):
        return np.empty((0, 304, 304), dtype=bool), scores
    masks = result.masks.data.cpu().numpy()
    if masks.shape != (len(scores), size, size):
        raise ValueError('Unexpected mask dimensions')
    reduced = [cv2.resize(mask, (304, 304), interpolation=cv2.INTER_AREA) >= .5 for mask in masks]
    return np.asarray(reduced), scores


def mirror_consensus(masks, scores, reflected):
    keep = scores >= .50
    available = set(range(len(reflected)))
    for index in np.argsort(-scores, kind='stable'):
        best_overlap, best = 0., None
        for other in sorted(available):
            overlap = np.count_nonzero(masks[index] & reflected[other])
            if overlap:
                iou = overlap / np.count_nonzero(masks[index] | reflected[other])
                if iou > best_overlap:
                    best_overlap, best = iou, other
        if best_overlap >= .65:
            keep[index] = True
            available.remove(best)
    return keep


def run(weights, sample, images, size, output, confidence=.25, mirror_check=False):
    if not 0 < confidence < 1:
        raise ValueError('Confidence must be between zero and one')
    if size < 32 or size % 32:
        raise ValueError('Inference size must be a positive multiple of 32')
    model = load_model(weights)
    with output.open('w') as stream:
        for row in json.loads((sample / 'cartons.json').read_text()):
            with Image.open(images / row['file_name']) as raw:
                image = ImageOps.exif_transpose(raw).convert('RGB')
                if image.size != (row['width'], row['height']):
                    raise ValueError('Unexpected dimensions')
                view = np.asarray(image.resize((size, size), Image.Resampling.BILINEAR))
            masks, scores = predict(model, view, size, confidence)
            if mirror_check and len(masks):
                reflected, _ = predict(model, view[:, ::-1], size, confidence)
                keep = mirror_consensus(masks, scores, reflected[:, :, ::-1])
                masks, scores = masks[keep], scores[keep]
            runs = encode_instances(masks, scores)
            stream.write(json.dumps({'image': row['file_name'], 'runs': runs})+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('weights', 'sample', 'images', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--size', type=int, default=640)
    parser.add_argument('--confidence', type=float, default=.25)
    parser.add_argument('--mirror-check', action='store_true', help='Require reflected mask IoU >= .65 for scores below .50')
    run(**vars(parser.parse_args()))
