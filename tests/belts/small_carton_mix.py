"""Paste one small annotated carton onto each training belt background per sample."""
import argparse
import json
from pathlib import Path
import random

import cv2
import numpy as np


def prepare(source, output):
    sources = json.loads((source / 'sources.json').read_text())
    photos = sources['positive']
    belts = sorted((source / 'images').glob('empty-*.png'))
    if len(belts) != len(sources['empty']) or not belts or not photos:
        raise ValueError('Expected the prepared parcel_empty_clip_mix directory')
    output.mkdir()
    images, labels = output / 'images', output / 'labels'
    images.mkdir()
    labels.mkdir()
    rng = random.Random(812)
    for i, photo in enumerate(photos):
        image = cv2.imread(str(source / 'images' / photo))
        height, width = image.shape[:2]
        contours = []
        for line in (source / 'labels' / Path(photo).with_suffix('.txt')).read_text().splitlines():
            values = line.split()
            if values and values[0] == '0':
                polygon = np.asarray(values[1:], dtype=float).reshape(-1, 2) * [width, height]
                polygon = np.clip(np.rint(polygon), [0, 0], [width-1, height-1]).astype(np.int32)
                if cv2.contourArea(polygon) >= 100:
                    contours.append(polygon)
        if not contours:
            continue
        polygon = rng.choice(contours)
        x, y, w, h = cv2.boundingRect(polygon)
        scale = rng.uniform(18, 46) / max(w, h)
        sw, sh = max(1, round(w * scale)), max(1, round(h * scale))
        background = cv2.imread(str(rng.choice(belts)))
        bh, bw = background.shape[:2]
        dx, dy = rng.randrange(bw-sw+1), rng.randrange(bh-sh+1)
        alpha = np.zeros((h, w), np.uint8)
        cv2.fillPoly(alpha, [polygon - [x, y]], 255)
        alpha = alpha.astype(np.float32) / 255
        color = image[y:y+h, x:x+w] * alpha[..., None]
        color = cv2.resize(color, (sw, sh), interpolation=cv2.INTER_AREA)
        alpha = cv2.resize(alpha, (sw, sh), interpolation=cv2.INTER_AREA)
        target = background[dy:dy+sh, dx:dx+sw]
        target[:] = np.rint(color + target * (1 - alpha[..., None])).clip(0,255)
        points = ((polygon - [x,y] + .5) * [sw/w,sh/h] + [dx,dy]) / [bw,bh]
        name = f'carton-{i:04d}'
        if not cv2.imwrite(str(images / (name + '.png')), background):
            raise OSError(name)
        (labels / (name + '.txt')).write_text('0 ' + ' '.join(f'{v:.7f}' for v in points.flat) + '\n')
    (output / 'data.yaml').write_text(f'train: [{source.resolve()}/images, {images.resolve()}]\nval: {source.resolve()}/images\nnames: [parcel]\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    prepare(**vars(parser.parse_args()))
