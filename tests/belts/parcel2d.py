"""Decode the pinned, annotated RGB splits of Parcel2D Real (Zenodo 8031971)."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

SPLITS = {
    'validation': (96, 124, 'c82478711f2dd06653b338ea071ff3a6a8e35e552d0d90e12893d608a396e369'),
    'test': (294, 408, 'ea06ad6bc6dbfd9114df85ab591db16aef2712f0f6164e9fca8005be2b994690'),
}


def annotations(data, split):
    count, instances, digest = SPLITS[split]
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected Parcel2D Real annotation file')
    doc = json.loads(data)
    images = doc['images']
    refs = {im['id']: [] for im in images}
    names = ['parcel2d_real/' + im['file_path'] for im in images]
    if (len(images) != count or len(refs) != count or len(set(names)) != count
            or len(doc['annotations']) != instances):
        raise ValueError('Incomplete split')
    for image, name in zip(images, names):
        if (image['width'], image['height']) != (1280, 960) or not (
                name.startswith(f'parcel2d_real/{split}/') and name.endswith('/00_rgb.png')):
            raise ValueError('Wrong RGB source')
    for obj in doc['annotations']:
        if obj['iscrowd'] or obj['category_name'] != 'normal box':
            raise ValueError('Unexpected annotation type')
        polygon, = obj['segmentation']
        if len(polygon) < 6 or len(polygon) % 2:
            raise ValueError('Invalid mask')
        scaled = [304 * x / (960 if i % 2 else 1280) for i, x in enumerate(polygon)]
        if not all(0 <= v <= 304 for v in scaled):
            raise ValueError('Out of bounds polygon')
        refs[obj['image_id']].append(scaled)
    polygons = list(refs.values())
    if not all(polygons):
        raise ValueError('Missing labels')
    return names, polygons


def bounds(polygon):
    x, y = polygon[::2], polygon[1::2]
    return [min(x), min(y), max(x)-min(x), max(y)-min(y)]


def decode(archive, folder, split):
    with zipfile.ZipFile(archive) as source:
        data = source.read(f'parcel2d_real/omni3d_json/parcel2d_real_{split}.json')
        names, polygons = annotations(data, split)
        folder.mkdir(parents=True, exist_ok=False)
        with (folder/'test.rgb').open('wb') as output:
            with subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'image2pipe', '-c:v', 'png',
                                   '-i', '-', '-vf', 'scale=304:304', '-pix_fmt', 'rgb24',
                                   '-f', 'rawvideo', '-'], stdin=subprocess.PIPE, stdout=output) as ff:
                with ff.stdin:
                    for name in names:
                        raw = source.read(name)
                        if raw[:8] != b'\x89PNG\r\n\x1a\n' or raw[16:24] != bytes.fromhex('00000500000003c0'):
                            raise ValueError(f'Unexpected image {name}')
                        ff.stdin.write(raw)
                if ff.wait():
                    raise RuntimeError('RGB decoding failed')
        if (folder/'test.rgb').stat().st_size != len(names)*304*304*3:
            raise ValueError('Incomplete RGB stream')
        labels = [[bounds(p) for p in frame] for frame in polygons]
        for key, rows in [('names', names), ('polygons', polygons), ('test', labels)]:
            (folder/f'{key}.json').write_text(json.dumps(rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--split', choices=SPLITS, required=True)
    args = parser.parse_args()
    decode(args.archive, args.folder, args.split)
