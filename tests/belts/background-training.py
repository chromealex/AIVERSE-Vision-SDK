"""Reproduce the three-epoch parcel background experiment using the reviewed training crops."""
import argparse
import json
from pathlib import Path

import cv2
from parcel_instance_masks import load_model


def prepare(data, output):
    rows = json.loads(Path(__file__).with_name('background-training-crops.json').read_text())
    images = sorted((data / 'images/train').glob('*.jpg'))
    if len(images) != 1638 or len(rows) != 30:
        raise ValueError('Expected the original Package-Seg training split and 30 reviewed crops')
    output.mkdir(parents=True, exist_ok=False)
    for folder in ('images', 'labels'):
        (output / folder).mkdir()
    for row in rows:
        source = data / 'images/train' / row['source']
        if source not in images or row['image'] != source.with_suffix('.png').name:
            raise ValueError('Invalid reviewed crop source')
        x, y, side = row['crop']
        image = cv2.imread(str(source))
        crop = image[y:y+side, x:x+side]
        if crop.shape != (side, side, 3) or not cv2.imwrite(str(output/'images'/row['image']), crop):
            raise ValueError('Invalid training crop')
        (output/'labels'/source.with_suffix('.txt').name).write_text('')
    samples = images + sorted((output/'images').glob('*.png'))
    (output/'training.txt').write_text(''.join(f'{file}\n' for file in samples))
    config = output/'data.yaml'
    config.write_text(f'path: {json.dumps(str(output))}\ntrain: training.txt\n'
                      f'val: {json.dumps(str(data/"images/val"))}\nnames: [parcel]\n')
    return config


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data', 'weights', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    config = prepare(args.data.resolve(), args.output.resolve())
    if not args.prepare_only:
        load_model(args.weights).train(data=str(config), epochs=3, batch=16, imgsz=320,
                                      device='cpu', workers=0, lr0=.0002, optimizer='AdamW',
                                      warmup_epochs=0, save_period=1, seed=42, plots=False,
                                      project=str(config.parent), name='training')
