"""Decode the fixed, sparsely annotated overhead sorting recording."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess


def decode(video, output):
    ref = json.loads(Path(__file__).with_name('sorting-reference.json').read_text())
    digest = hashlib.sha256()
    with video.open('rb') as src:
        for chunk in iter(lambda: src.read(1024*1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != ref['sha256']:
        raise ValueError('Expected the pinned file-001.mp4 recording')
    width, height = ref['raster']
    ids = list(map(int, ref['frames']))
    if ids != [(2*i+1)*ref['frameCount']//24 for i in range(12)]:
        raise ValueError('Unexpected frame sample')
    labels = []
    for row in ref['frames'].values():
        scaled = []
        for x, y, w, h in row:
            if not (0 <= x < x+w <= width and 0 <= y < y+h <= height):
                raise ValueError('Invalid visible bounds')
            scaled.append([x*304/width, y*304/height, w*304/width, h*304/height])
        labels.append(scaled)
    select = 'select=' + '+'.join(f'eq(n\\,{i})' for i in ids)
    rgb = subprocess.check_output(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(video),
        '-map', '0:v:0', '-vf', select+',scale=304:304', '-fps_mode', 'passthrough',
        '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
    if len(rgb) != len(ids)*304*304*3:
        raise ValueError('Incomplete video sample')
    output.mkdir()
    (output/'test.rgb').write_bytes(rgb)
    (output/'names.json').write_text(json.dumps([f'file-001.mp4#{i}' for i in ids]))
    (output/'test.json').write_text(json.dumps(labels))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    decode(args.video, args.output)
