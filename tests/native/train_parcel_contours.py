"""Refine a parcel segmenter with one photo per source and higher-resolution mask targets."""
import argparse
from pathlib import Path
import random

import torch
from ultralytics import YOLO
import yaml

from parcel_conveyor_composites import generate


def train(dataset, weights, output, stacked=None, equipment=None, empty_only=False):
    if empty_only and equipment is None:
        raise ValueError('The empty-only comparison requires an equipment dataset')
    dataset = dataset.resolve()
    output = output.resolve()
    sources = {}
    for image in sorted((dataset / 'images/train').glob('*.jpg')):
        source = image.stem.split('.rf.')[0]
        sources.setdefault(source, image)
    selected = random.Random(2612).sample(sorted(sources), 120)
    training = [sources[k] for k in selected[:96]]
    monitor = [sources[k] for k in selected[96:]]
    if stacked is not None:
        stacks = sorted((stacked.resolve() / 'images').glob('lscd-*.jpg'))
        if len(stacks) != 128:
            raise ValueError('Expected the prepared LSCD training subset of 128 photos')
        training.extend(stacks)
    output.mkdir(parents=True, exist_ok=False)
    if equipment is not None:
        training.extend(generate(equipment, [sources[k] for k in selected[:96]], output/'composites', empty_only=empty_only))
    for split, photos in [('train', training), ('monitor', monitor)]:
        (output / (split + '.txt')).write_text(''.join(f'{photo}\n' for photo in photos))
    config = output / 'dataset.yaml'
    config.write_text(yaml.safe_dump(dict(path=str(dataset), train=str(output/'train.txt'),
                                          val=str(output/'monitor.txt'), names=['parcel'])))
    torch.set_num_threads(4)
    model = YOLO(str(weights))
    if model.task != 'segment' or len(model.names) != 1:
        raise ValueError('Expected single-category segmentation weights')
    model.train(data=str(config), epochs=2, imgsz=384, batch=8, workers=0,
                device='cpu', freeze=10, mask_ratio=2, overlap_mask=False,
                mosaic=0., mixup=0., optimizer='AdamW', lr0=.0002, warmup_epochs=0,
                seed=2612, amp=False, plots=False, project=str(output), name='training')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('dataset', 'weights', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--stacked', type=Path, help='Add the separate LSCD training subset')
    parser.add_argument('--equipment', type=Path, help='Add empty equipment and labelled parcel composites')
    parser.add_argument('--empty-only', action='store_true', help='Use identical background exposure without pasted parcels')
    train(**vars(parser.parse_args()))
