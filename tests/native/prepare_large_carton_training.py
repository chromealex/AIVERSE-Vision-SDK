"""Prepare native-head refit images from train-only package photos and one empty recording."""
import argparse
import json
from pathlib import Path
import random
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'belts'))
from carton_masked_crops import lscd_examples, package_examples
from carton_support_controls import control_images


def composite_examples(photos, backgrounds):
    rng = random.Random(4802)
    for name, image, masks in lscd_examples(photos):
        cutouts = []
        for mask in masks:
            x, y, w, h = cv2.boundingRect(mask.astype(np.uint8))
            if min(w, h) < 20 or x == 0 or y == 0 or x+w == 304 or y+h == 304:
                continue
            if mask.sum() >= .5*w*h:
                cutouts.append((x, y, w, h, mask))
        if not cutouts:
            continue
        for index in range(4):
            x, y, w, h, mask = rng.choice(cutouts)
            scale = (304**2 * rng.uniform(.12, .32) / (w*h))**.5
            scale = min(scale, 288 / max(w, h))
            size = max(1, round(w*scale)), max(1, round(h*scale))
            patch = cv2.resize(image[y:y+h, x:x+w], size)
            alpha = cv2.resize(mask[y:y+h, x:x+w].astype(np.float32), size)
            bw, bh = size
            left, top = rng.randrange(305-bw), rng.randrange(305-bh)
            region = np.s_[top:top+bh, left:left+bw]
            canvas = rng.choice(backgrounds).copy()
            canvas[region] = np.rint(canvas[region]*(1-alpha[..., None]) + patch*alpha[..., None]).astype(np.uint8)
            visible = np.zeros((304, 304), bool)
            visible[region] = alpha >= .5
            yield f'images/train/lscd/{name}#composite-{index}', canvas, [visible]


def prepare(archive, controls, output, negative_source, lscd=None):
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
        backgrounds = []
        for i, (source, image) in enumerate(control_images(controls)):
            if source == negative_source:
                backgrounds.append(image)
                write(stream, f'images/train/background/{source}#{i}', image, [])
        if len(names) == photos:
            raise ValueError('No frames from requested negative recording')
        if lscd:
            for name, image, masks in composite_examples(lscd, backgrounds):
                write(stream, name, image, masks)
    (output/'names.json').write_text(json.dumps(names))
    (output/'polygons.json').write_text(json.dumps(labels))
    print(f'{photos} photo views, {len(backgrounds)} negative frames from {negative_source}, '
          f'{len(names)-photos-len(backgrounds)} composite frames')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('archive', 'controls', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--lscd', type=Path, help='Add large train-split carton cutouts on training backgrounds')
    parser.add_argument('--negative-source', required=True)
    prepare(**vars(parser.parse_args()))
