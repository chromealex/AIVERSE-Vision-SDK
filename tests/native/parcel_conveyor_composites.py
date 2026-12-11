"""Generate paired empty equipment and labelled carton composites from training inputs."""
import json
import random

import cv2
import numpy as np


def training_cutouts(photos):
    cutouts = []
    for path in photos:
        image = cv2.imread(str(path))
        if image is None:
            raise ValueError(f'Could not decode {path}')
        h, w = image.shape[:2]
        labels = path.parents[2] / 'labels' / path.parent.name / (path.stem + '.txt')
        for line in labels.read_text().splitlines():
            polygon = np.asarray(line.split()[1:], dtype=float).reshape(-1, 2)
            if polygon.min() < .01 or polygon.max() > .99:
                continue
            points = np.rint(polygon * [w, h]).astype(np.int32)
            x, y, width, height = cv2.boundingRect(points)
            if min(width, height) >= 24 and cv2.contourArea(points) >= .45 * width * height:
                cutouts.append((image[y:y+height, x:x+width].copy(), points - [x, y]))
    if not cutouts:
        raise ValueError('No complete parcel polygons in training frames')
    return cutouts


def generate(equipment, photos, destination, *, empty_only=False):
    names = json.loads((equipment/'names.json').read_text())
    polygons = json.loads((equipment/'polygons.json').read_text())
    if (not names or len(names) != len(polygons) or any(polygons)
            or not all(n.startswith('Baggage_handling_system_in_operation.webm@') for n in names)):
        raise ValueError('Expected annotated empty baggage-equipment training frames')
    backgrounds = np.memmap(equipment/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),304,304,3)
    images, labels = destination/'images', destination/'labels'
    images.mkdir(parents=True)
    labels.mkdir()
    cutouts = [] if empty_only else training_cutouts(photos)
    rng = random.Random(2612)
    result = []
    for i, rgb in enumerate(backgrounds):
        for count in range(3):
            frame = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            rows = []
            parcel_count = 0 if empty_only else count
            for slot in range(parcel_count):
                patch, points = rng.choice(cutouts)
                h, w = patch.shape[:2]
                scale = rng.randint(55, 134) / max(h, w)
                nw, nh = max(1, round(w*scale)), max(1, round(h*scale))
                left, right = (slot * 152, (slot + 1) * 152) if parcel_count == 2 else (0, 304)
                x = rng.randint(left, right - nw)
                y = rng.randint(0,304-nh)
                scaled = np.clip(np.rint(points * [nw/w, nh/h]), [0,0], [nw-1,nh-1]).astype(np.int32)
                mask = np.zeros((nh,nw), np.uint8)
                cv2.fillPoly(mask, [scaled], 1)
                resized = cv2.resize(patch, (nw,nh), interpolation=cv2.INTER_AREA)
                region = frame[y:y+nh, x:x+nw]
                np.copyto(region, resized, where=mask[..., None].astype(bool))
                normalized = (scaled + [x,y]) / 304
                rows.append('0 ' + ' '.join(f'{v:.7f}' for v in normalized.flat))
            name = f'equipment-{i:03}-{count}'
            path = images / (name + '.png')
            if not cv2.imwrite(str(path), frame):
                raise OSError(f'Could not write {path}')
            (labels/(name+'.txt')).write_text(''.join(row+'\n' for row in rows))
            result.append(path)
    return result
