"""Find confident parcel detections on annotation-free crops from the training split."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from parcel_instance_masks import load_model


def candidates(image, label):
    height, width = image.shape[:2]
    occupied = np.zeros((height, width), dtype=np.uint8)
    for line in label.read_text().splitlines():
        coords = np.array(line.split()[1:], dtype=float).reshape(-1, 2)
        if len(coords) < 3 or not np.isfinite(coords).all() or coords.min() < 0 or coords.max() > 1:
            raise ValueError(f'Invalid polygon in {label}')
        pixels = np.rint(coords * [width, height]).astype(np.int32)
        cv2.fillPoly(occupied, [pixels], 1)
    occupied = cv2.dilate(occupied, np.ones((11, 11), dtype=np.uint8))
    # Prefer broad views, including the conveyor and its surroundings.
    for fraction in (.65, .5, .35):
        side = int(min(height, width) * fraction)
        boxes = []
        for y in np.linspace(0, height - side, 4, dtype=int):
            for x in np.linspace(0, width - side, 4, dtype=int):
                if not occupied[y:y+side, x:x+side].any():
                    boxes.append((int(x), int(y), side))
        if boxes:
            return [boxes[0], boxes[-1]] if len(boxes) > 1 else boxes
    return []


def mine(data, weights, output):
    model = load_model(weights)
    output.mkdir(parents=True, exist_ok=False)
    images = output / 'images'
    images.mkdir()
    sources = {}
    for file in sorted((data / 'images/train').glob('*.jpg')):
        sources.setdefault(file.name.split('.rf.')[0], file)
    if not sources:
        raise ValueError('Missing training images')
    reviewed = 0
    selected = []
    for file in sources.values():
        image = cv2.imread(str(file))
        boxes = candidates(image, data / 'labels/train' / (file.stem + '.txt'))
        if not boxes:
            continue
        crops = [image[y:y+s, x:x+s] for x, y, s in boxes]
        results = model.predict(crops, imgsz=320, conf=.25, device='cpu', verbose=False)
        scores = [float(r.boxes.conf.max()) if len(r.boxes) else 0 for r in results]
        reviewed += len(crops)
        best = int(np.argmax(scores))
        if scores[best] >= .25:
            name = file.stem + '.png'
            if not cv2.imwrite(str(images / name), crops[best]):
                raise OSError(name)
            selected.append(dict(source=file.name, crop=boxes[best], image=name, score=scores[best]))
    (output / 'manifest.json').write_text(json.dumps(dict(sources=len(sources), tested=reviewed,
                                                         selected=selected), indent=2))
    print(f'{len(sources)} source groups, {reviewed} background candidates, {len(selected)} selected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data', 'weights', 'output'):
        parser.add_argument(key, type=Path)
    mine(**vars(parser.parse_args()))
