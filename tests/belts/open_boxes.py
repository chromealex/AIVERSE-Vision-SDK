"""Decode a fixed, external Open Images box subset without training on it."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tempfile
import urllib.request
from zipfile import ZipFile

import numpy as np
from PIL import Image

MANIFEST = Path(__file__).with_name('open-boxes.json')
SIDE = 304


def checked(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected Open Images file content')
    return data


def source(folder, filename, url, download):
    file = folder / filename
    if download and not file.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            local = Path(temp) / 'download'
            urllib.request.urlretrieve(url, local)
            local.rename(file)
    return file


def fit(image, side, *, mask=False):
    if side not in (304, 152, 76):
        raise ValueError('Expected side length 304, 152 or 76')
    method = Image.Resampling.NEAREST if mask else Image.Resampling.BILINEAR
    resized = image.resize((side, side), method)
    result = Image.new(image.mode, (SIDE, SIDE), 0 if mask else (114, 114, 114))
    offset = (SIDE-side)//2
    result.paste(resized, (offset, offset))
    return result


def mask_data(data, side=SIDE):
    with Image.open(io.BytesIO(data), formats=('PNG',)) as image:
        pixels = np.asarray(fit(image.convert('L'), side, mask=True)) > 0
    y, x = np.where(pixels)
    if not len(x):
        raise ValueError('Empty reference mask')
    bounds = [int(x.min()), int(y.min()), int(np.ptp(x)+1), int(np.ptp(y)+1)]
    return bounds, np.packbits(pixels, bitorder='little').tobytes()


def decode(folder, out, download=False, side=SIDE):
    items = json.loads(MANIFEST.read_bytes())
    names, boxes, masks, images = [], [], [], []
    for row in items:
        key, split = row['ImageID'], row['Subset']
        name = key + '.jpg'
        jpg = source(folder, name, f'https://open-images-dataset.s3.amazonaws.com/{split}/{name}', download)
        with Image.open(io.BytesIO(checked(jpg.read_bytes(), row['sha256'])), formats=('JPEG',)) as image:
            pixels = fit(image.convert('RGB'), side)
            images.append(pixels.tobytes())
        names.append(f'open-images/{side}/{split}/{name}')
        archive = f'{split}-masks-{key[0]}.zip'
        url = f'https://storage.googleapis.com/openimages/v5/{split}-masks/{archive}'
        frame = []
        with ZipFile(source(folder, archive, url, download)) as z:
            for filename, digest in row['masks'].items():
                box, mask = mask_data(checked(z.read(filename), digest), side)
                frame.append(box)
                masks.append(mask)
        boxes.append(frame)
    if len(set(images)) != 14 or len(images) != 14 or len(masks) != 50:
        raise ValueError('Wrong number of separate photographs or masks')
    out.mkdir(parents=True, exist_ok=True)
    (out/'names.json').write_text(json.dumps(names))
    (out/'test.json').write_text(json.dumps(boxes))
    (out/'test.rgb').write_bytes(b''.join(images))
    (out/'masks.bin').write_bytes(b''.join(masks))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--download', action='store_true', help='Fetch missing JPEGs and mask archives')
    parser.add_argument('--side', type=int, choices=(304, 152, 76), default=304)
    args = parser.parse_args()
    decode(args.folder, args.out, args.download, args.side)
