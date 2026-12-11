"""Prepare native-head refit images from train-only package photos and one empty recording."""
import argparse
import json
from pathlib import Path
import random
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'belts'))
from carton_masked_crops import package_examples
from carton_support_controls import control_images


def prepare(archive, controls, output, negative_source):
    output.mkdir(exist_ok=False)
    names, labels = [], []
    rng = random.Random(4801)
    def write(stream, name, image, masks):
        boxes = []
        for mask in masks:
            x, y, w, h = cv2.boundingRect(mask.astype(np.uint8))
            if w > 0 and h > 0:
                boxes.append([x, y, x+w, y, x+w, y+h, x, y+h])
        stream.write(np.ascontiguousarray(image[:, :, ::-1]).tobytes())
        names.append(name)
        labels.append(boxes)
    with (output / 'test.rgb').open('xb') as stream:
        for name, image, masks in package_examples(archive):
            write(stream, name, image, masks)
            candidates = [m for m in masks if m.sum() >= 100]
            if not candidates:
                continue
            x, y, w, h = cv2.boundingRect(rng.choice(candidates).astype(np.uint8))
            size = max(80, min(224, 2 * max(w, h)))
            left = int(np.clip(x+w//2-rng.randrange(size//3, 2*size//3), 0, 304-size))
            top = int(np.clip(y+h//2-rng.randrange(size//3, 2*size//3), 0, 304-size))
            tile = np.s_[top:top+size, left:left+size]
            enlarged = [cv2.resize(m[tile].astype(np.uint8), (304, 304), interpolation=cv2.INTER_NEAREST_EXACT)
                        for m in masks if m[tile].any()]
            write(stream, name+'#zoom', cv2.resize(image[tile], (304, 304)), enlarged)
        photos = len(names)
        for i, (source, image) in enumerate(control_images(controls)):
            if source == negative_source:
                write(stream, f'images/train/background/{source}#{i}', image, [])
        if len(names) == photos:
            raise ValueError('No frames from requested negative recording')
    (output/'names.json').write_text(json.dumps(names))
    (output/'polygons.json').write_text(json.dumps(labels))
    print(f'{photos} photo views and {len(names)-photos} negative frames from {negative_source}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('archive', 'controls', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--negative-source', required=True)
    prepare(**vars(parser.parse_args()))
