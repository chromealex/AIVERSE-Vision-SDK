"""Replace background pixels in half of a prepared parcel training mix."""
import argparse
import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw


def prepare(source, output):
    sources = json.loads((source / 'sources.json').read_text())
    negatives = sorted((source / 'images').glob('empty-*.png'))
    if len(negatives) != len(sources['empty']) or not negatives or not sources['heldOutClips']:
        raise ValueError('Expected training backgrounds and a held-out recording')
    output.mkdir()
    images = output / 'images'
    images.mkdir()
    shutil.copytree(source / 'labels', output / 'labels')
    for photo in negatives:
        shutil.copyfile(photo, images / photo.name)
    swaps = {}
    for i, name in enumerate(sources['positive']):
        photo = source / 'images' / name
        labels = (source / 'labels' / photo.with_suffix('.txt').name).read_text().splitlines()
        if i % 2 or not labels:
            shutil.copyfile(photo, images / name)
            continue
        with Image.open(photo) as original:
            width, height = original.size
            mask = Image.new('L', original.size)
            draw = ImageDraw.Draw(mask)
            for label in labels:
                category, *coords = label.split()
                if category != '0' or len(coords) < 6 or len(coords) % 2:
                    raise ValueError(f'Invalid parcel polygon in {name}')
                draw.polygon([(float(x)*width, float(y)*height)
                              for x,y in zip(coords[::2],coords[1::2])], fill=255)
            background = negatives[(i//2) % len(negatives)]
            with Image.open(background) as empty:
                image = Image.composite(original.convert('RGB'), empty.convert('RGB').resize(original.size), mask)
                image.save(images / name, quality=95)
            swaps[name] = background.name
    (output / 'data.yaml').write_text(f'path: {output.resolve()}\ntrain: images\nval: images\nnames: [parcel]\n')
    (output / 'sources.json').write_text(json.dumps(dict(**sources, swaps=swaps), indent=2))
    print(f'{len(swaps)} composite training photos')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    prepare(args.source, args.output)
