"""Decode the fixed, sparsely annotated overhead sorting recording."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess


def sample(video, ref):
    digest = hashlib.sha256()
    with video.open('rb') as src:
        for chunk in iter(lambda: src.read(1024*1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != ref['sha256']:
        raise ValueError(f'Unexpected recording {video}')
    width, height = ref['raster']
    ids = list(map(int, ref['frames']))
    if not ids or ids != sorted(set(ids)) or ids[0] < 0:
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
    return rgb, labels, ids


def decode(video, output, second=None, holdout=False, extra=False):
    if second is None:
        manifest = 'sorting-extra.json' if extra else 'sorting-holdout.json' if holdout else 'sorting-reference.json'
        ref = json.loads(Path(__file__).with_name(manifest).read_text())
        expected = ([1800+3600*i for i in range(6)] if extra else
                    [(2*i+1)*ref['frameCount']//24 for i in range(12)])
        if list(map(int, ref['frames'])) != expected:
            raise ValueError('Unexpected frame sample')
        inputs = [(video, dict(ref, file=Path(ref['source']).name))]
    else:
        clips = json.loads(Path(__file__).with_name('grasp-reference.json').read_text())['clips']
        inputs = [(path, dict(clip, raster=[304, 304]))
                  for path, clip in zip((video, second), clips, strict=True)]
    buffers, labels, names = [], [], []
    for path, ref in inputs:
        data, rows, ids = sample(path, ref)
        buffers.append(data)
        labels.extend(rows)
        names.extend(f"{ref['file']}#{i}" for i in ids)
    rgb = b''.join(buffers)
    output.mkdir()
    (output/'test.rgb').write_bytes(rgb)
    (output/'names.json').write_text(json.dumps(names))
    (output/'test.json').write_text(json.dumps(labels))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('output', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--extra', action='store_true', help='Six additional file-002 timestamps')
    mode.add_argument('--holdout', action='store_true', help='Use file-002.mp4')
    mode.add_argument('--grasp-second', type=Path,
                        help='Use the grasp regression with top.mp4 as video and file-001.mp4 here')
    args = parser.parse_args()
    decode(args.video, args.output, args.grasp_second, args.holdout, args.extra)
