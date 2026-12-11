"""Prepare a deterministic fine-tuning sample of ordinary and small-parcel training scenes."""
import argparse
from pathlib import Path
import random


def small_count(label):
    count = 0
    for line in label.read_text().splitlines():
        coords = list(map(float, line.split()[1:]))
        xs, ys = coords[::2], coords[1::2]
        if len(xs) < 3 or len(xs) != len(ys):
            raise ValueError(f'Invalid polygon in {label}')
        width = (max(xs) - min(xs)) * 304
        height = (max(ys) - min(ys)) * 304
        if width * height < 900:
            count += 1
    return count


def prepare(dataset, output):
    images = sorted((dataset/'images/train').glob('*.jpg'))
    if len(images) != 1638:
        raise ValueError('Expected the original Package-Seg training partition')
    ranked = sorted(images, key=lambda p: -small_count(dataset/'labels/train'/p.with_suffix('.txt').name))
    chosen = sorted(ranked[:128] + random.Random(42).sample(ranked[128:], 128))
    output.mkdir(parents=True, exist_ok=False)
    train = output/'train.txt'
    train.write_text(''.join(f'{image.resolve()}\n' for image in chosen))
    (output/'data.yaml').write_text(f'path: {dataset.resolve()}\ntrain: {train.resolve()}\nval: images/val\nnames: [parcel]\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('output', type=Path)
    prepare(**vars(parser.parse_args()))
