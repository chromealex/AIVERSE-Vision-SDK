"""Prepare the fixed LSCD one-class validation sample for the 304 px SDK raster."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageOps


def prepare(annotations, images, output, second_sample=False):
    raw = annotations.read_bytes()
    if hashlib.sha256(raw).hexdigest() != '0ca132ab3601d764ef249f6adb5d09cf58f8820fee9fc1d9d8b1fcf051a48a28':
        raise ValueError('Unexpected LSCD one-class validation annotation digest')
    data = json.loads(raw)
    if data['categories'] != [{'id': 1, 'name': 'Carton'}] or len(data['images']) != 1000:
        raise ValueError('Expected the one-class LSCD validation annotations')
    ordered = sorted(data['images'], key=lambda row: hashlib.sha256(str(row['id']).encode()).digest())
    selected = ordered[40:80] if second_sample else ordered[:40]
    labels = {row['id']: [] for row in selected}
    for obj in data['annotations']:
        if obj['image_id'] not in labels:
            continue
        if obj['category_id'] != 1 or obj.get('iscrowd') or not obj['segmentation']:
            raise ValueError('Unsupported carton annotation')
        labels[obj['image_id']].append(obj['segmentation'])
    output.mkdir(parents=True, exist_ok=True)
    records = []
    with (output / 'test.rgb').open('wb') as pixels:
        for row in selected:
            name = row['file_name']
            with Image.open(images / name) as image:
                if image.size != (row['width'], row['height']):
                    image = ImageOps.exif_transpose(image)
                if image.size != (row['width'], row['height']):
                    raise ValueError('Wrong source dimensions for '+name)
                pixels.write(image.convert('RGB').resize((304, 304), Image.Resampling.BILINEAR).tobytes())
            records.append({**row, 'instances': labels[row['id']]})
    (output / 'names.json').write_text(json.dumps([row['file_name'] for row in records]))
    (output / 'cartons.json').write_text(json.dumps(records))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('annotations', 'images', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--second-sample', action='store_true', help='Use ranks 41 to 80 of the same ID ordering')
    prepare(**vars(parser.parse_args()))
