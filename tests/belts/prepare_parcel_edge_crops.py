"""Build the fixed 48-image edge-crop experiment from Package-Seg training photos."""
import argparse
from pathlib import Path

import cv2
import numpy as np


def crop_labels(shapes, x, y, size):
    labels = []
    touches_edge = False
    for polygon in shapes:
        mask = np.zeros((size, size), np.uint8)
        cv2.fillPoly(mask, [np.rint(polygon - [x, y]).astype(np.int32)], 1)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if len(contours) > 1:
            return []
        if not contours or cv2.contourArea(contours[0]) < 4:
            continue
        contour = contours[0]
        touches_edge |= bool(np.any(contour == 0) or np.any(contour == size - 1))
        normalized = (contour.ravel() + .5) / size
        labels.append('0 ' + ' '.join(f'{v:.6f}' for v in normalized))
    return labels if touches_edge else []


def prepare(source, output):
    photos = {}
    for path in sorted((source / 'images/train').glob('*.jpg')):
        photos.setdefault(path.name.split('.rf.')[0], path)
    output.mkdir(parents=True, exist_ok=False)
    images = output / 'images/train'
    labels = output / 'labels/train'
    images.mkdir(parents=True)
    labels.mkdir(parents=True)
    rng = np.random.default_rng(411)
    count = 0
    for path in rng.permutation(list(photos.values())):
        image = cv2.imread(str(path))
        h, w = image.shape[:2]
        name = path.with_suffix('.txt').name
        lines = (source / 'labels/train' / name).read_text().splitlines()
        shapes = [np.array(row.split()[1:], float).reshape(-1, 2) * [w, h] for row in lines if row.strip()]
        if not shapes:
            continue
        chosen = shapes[rng.integers(len(shapes))]
        lo, hi = chosen.min(axis=0), chosen.max(axis=0)
        size = int(np.clip(max(hi - lo) * 1.5, 64, min(h, w)))
        center = (lo + hi) / 2
        center[count % 2] += size * (.4 if count % 4 < 2 else -.4)
        x, y = np.clip((center - size / 2).astype(int), [0, 0], [w - size, h - size])
        rows = crop_labels(shapes, x, y, size)
        if rows:
            crop = cv2.resize(image[y:y + size, x:x + size], (320, 320))
            if not cv2.imwrite(str(images / path.name), crop):
                raise OSError(f'Could not write {path.name}')
            (labels / name).write_text('\n'.join(rows) + '\n')
            count += 1
            if count == 48:
                return
    raise ValueError(f'Only {count} eligible training crops')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    prepare(args.source, args.output)
