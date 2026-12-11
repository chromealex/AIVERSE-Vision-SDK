"""Refine parcel hypotheses with whole-image contour proposals; never supply annotation prompts."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from ultralytics import FastSAM
from parcel_instance_masks import encode_instances


def unpack(runs):
    flat = np.zeros(304*304, dtype=bool)
    for start, length in zip(runs[::2], runs[1::2], strict=True):
        flat[start:start+length] = True
    return flat.reshape(304, 304)


def refine(seeds, segments):
    areas = [mask.sum() for mask in segments]
    used = set()
    refined = []
    for seed in seeds:
        count = seed.sum()
        best, best_score = None, 0
        for i, (segment, area) in enumerate(zip(segments, areas, strict=True)):
            if not count or not .8*count <= area <= 5*count:
                continue
            overlap = np.count_nonzero(segment & seed)
            if overlap >= .80*count:
                quality = overlap / (area+count-overlap)
                if quality > best_score:
                    best, best_score = i, quality
        if best is None:
            refined.append(seed)
        elif best not in used:
            used.add(best)
            refined.append(segments[best])
    return refined


def export(weights, dataset, predictions, output):
    if hashlib.sha256(weights.read_bytes()).hexdigest() != 'c9f78716a81c7aff0d608ccc73e1b82ab3aaad86005049f6a92106a0be6d0844':
        raise ValueError('Expected the Ultralytics v8.3.0 FastSAM-s checkpoint')
    model = FastSAM(weights)
    names = json.loads((dataset/'names.json').read_text())
    images = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with predictions.open() as stream, output.open('w') as dest:
        for name, image, line in zip(names, images, stream, strict=True):
            row = json.loads(line)
            if name != row['image']:
                raise ValueError('Frame names differ')
            runs = row['runs']
            if runs:
                bgr = np.ascontiguousarray(image[:,:,::-1])
                result, = model.predict(bgr, imgsz=640, retina_masks=True, conf=.4, iou=.9,
                                        device='cpu', verbose=False)
                if result.masks is not None:
                    masks = refine([unpack(item) for item in runs], result.masks.data.cpu().numpy().astype(bool))
                    runs = encode_instances(np.stack(masks), -np.arange(len(masks)))
            dest.write(json.dumps(dict(image=name, runs=runs))+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights', 'dataset', 'predictions', 'output'):
        parser.add_argument(key, type=Path)
    export(**vars(parser.parse_args()))
