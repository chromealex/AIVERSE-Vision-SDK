"""Prepare the first LSCD/Package-Seg transfer experiment, with frozen sampling."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageOps


def order(value):
    return hashlib.sha256(str(value).encode()).digest()


def prepare(source, package, backgrounds, audit, output):
    labels = json.loads((source/'instances_train2017.json').read_text())
    selected = sorted(labels['images'],key=lambda row: order(row['id']))[:128]
    instances = defaultdict(list)
    for obj in labels['annotations']:
        instances[obj['image_id']].append(obj)
    heldout = {hashlib.sha256(path.read_bytes()).digest() for path in audit.iterdir() if path.is_file()}
    files = []
    output.mkdir(parents=True,exist_ok=False)
    (output/'images').mkdir()
    (output/'labels').mkdir()
    for row in selected:
        path = source/'images'/row['file_name']
        if hashlib.sha256(path.read_bytes()).digest() in heldout:
            raise ValueError('A selected training image occurs in the audit')
        with Image.open(path) as raw:
            image = ImageOps.exif_transpose(raw).convert('RGB')
            if image.size != (row['width'],row['height']):
                raise ValueError('Unexpected dimensions for '+str(path))
            dest = output/'images'/f"lscd-{row['id']}.jpg"
            image.resize((640,640),Image.Resampling.LANCZOS).save(dest,quality=92)
        lines = []
        for obj in instances[row['id']]:
            if len(obj['segmentation'])!=1 or obj.get('iscrowd') or obj['category_id']!=1:
                raise ValueError('Expected single-part carton polygons')
            points = obj['segmentation'][0]
            xy = [min(1,max(0,value/(row['height'] if i%2 else row['width']))) for i,value in enumerate(points)]
            lines.append('0 '+' '.join(f'{v:.7f}' for v in xy))
        (output/'labels'/dest.with_suffix('.txt').name).write_text('\n'.join(lines)+'\n')
        files.append(dest)
    package_images = sorted((package/'images/train').glob('*.jpg'),key=lambda p: order(p.name))
    # Keep one Roboflow augmentation per original source in the mixture.
    originals = {}
    for image in package_images:
        originals.setdefault(image.name.split('.rf.')[0],image)
    files.extend(list(originals.values())[:128])
    controls = sorted((backgrounds/'images').glob('*.png'))
    if len(controls)!=30 or len(files)!=256:
        raise ValueError('Missing training images')
    files.extend(controls)
    (output/'training.txt').write_text(''.join(f'{p}\n' for p in files))
    (output/'data.yaml').write_text(f'path: {json.dumps(str(output))}\ntrain: training.txt\n'
                                    f'val: {json.dumps(str(package/"images/val"))}\nnames: [parcel]\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','package','backgrounds','audit','output'):
        parser.add_argument(name,type=lambda p: Path(p).resolve())
    prepare(**vars(parser.parse_args()))
