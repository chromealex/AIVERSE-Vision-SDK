"""Build training-only four-image mosaics for small, densely packed parcel masks."""
import argparse
import hashlib
import json
from pathlib import Path
import random
from zipfile import ZipFile

import cv2
import numpy as np
from parcel_instance_masks import load_model


def source_key(name):
    return Path(name).name.split('.rf.')[0]


def prepare(archive, data, output):
    with ZipFile(archive) as files:
        images = {s: sorted(n for n in files.namelist() if n.startswith(f'images/{s}/')
                            and n.endswith('.jpg')) for s in ('train', 'val', 'test')}
        if [len(images[s]) for s in ('train', 'val', 'test')] != [1638, 267, 292]:
            raise ValueError('Unexpected Package-Seg split')
        train = images['train']
        held = images['val'] + images['test']
        held_hashes = {hashlib.sha256(files.read(n)).digest() for n in held}
        if set(map(source_key, train)).intersection(map(source_key, held)):
            raise ValueError('Source name shared between training and evaluation')
        groups = {}
        for n in train:
            source = data / n
            digest = hashlib.sha256(files.read(n)).digest()
            label = str(Path(n.replace('images/', 'labels/', 1)).with_suffix('.txt'))
            if (digest in held_hashes or hashlib.sha256(source.read_bytes()).digest() != digest
                    or (data/label).read_bytes() != files.read(label)):
                raise ValueError(f'Training split or local annotation mismatch: {n}')
            groups.setdefault(source_key(n), []).append(n)
        rng = random.Random(42)
        names = [rng.choice(groups[k]) for k in sorted(groups)]
        rng.shuffle(names)
        output.mkdir(parents=True, exist_ok=False)
        for folder in ('images', 'labels'):
            (output/folder).mkdir()
        manifest = []
        for i in range(len(names)//4):
            group = names[4*i:4*i+4]
            canvas = np.empty((640, 640, 3), dtype=np.uint8)
            labels = []
            for slot, n in enumerate(group):
                col, row = slot%2, slot//2
                image = cv2.imread(str(data/n))
                if image.shape != (640, 640, 3):
                    raise ValueError(f'Unexpected image shape: {n}')
                canvas[320*row:320*(row+1), 320*col:320*(col+1)] = cv2.resize(
                    image, (320, 320), interpolation=cv2.INTER_AREA)
                label = (data/n.replace('images/', 'labels/', 1)).with_suffix('.txt')
                for line in label.read_text().splitlines():
                    category, *coords = line.split()
                    xy = np.array(coords, dtype=float).reshape(-1, 2)
                    if len(xy) < 3 or not np.isfinite(xy).all() or xy.min()<0 or xy.max()>1:
                        raise ValueError(f'Invalid source polygon: {n}')
                    xy = (xy+[col, row])*.5
                    labels.append(category+' '+' '.join(f'{v:.9f}' for v in xy.ravel()))
            stem = f'dense-{i:03}'
            if not cv2.imwrite(str(output/'images'/(stem+'.png')), canvas):
                raise OSError(stem)
            (output/'labels'/(stem+'.txt')).write_text('\n'.join(labels)+'\n' if labels else '')
            manifest.append(dict(mosaic=stem, sources=group, instances=len(labels)))
        (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        paths = [data/n for n in train]+sorted((output/'images').glob('*.png'))
        (output/'training.txt').write_text(''.join(f'{p}\n' for p in paths))
        config = output/'data.yaml'
        config.write_text(f'path: {json.dumps(str(output))}\ntrain: training.txt\n'
                          f'val: {json.dumps(str(data/"images/val"))}\nnames: [parcel]\n')
        return config


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('archive', 'data', 'weights', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    config = prepare(args.archive, args.data.resolve(), args.output.resolve())
    if not args.prepare_only:
        load_model(args.weights).train(data=str(config), epochs=3, batch=16, imgsz=320,
                                      device='cpu', workers=0, lr0=.0002, optimizer='AdamW',
                                      warmup_epochs=0, save_period=1, seed=42, plots=False,
                                      project=str(config.parent), name='training')
