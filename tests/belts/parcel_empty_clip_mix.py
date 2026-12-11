"""Prepare a small Package-Seg training mix with empty belts from named recordings."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image


def prepare(package, controls, output, train_clips, positive_limit=96, min_dense=0):
    names = json.loads((controls/'names.json').read_text())
    polygons = json.loads((controls/'polygons.json').read_text())
    if not names or len(names) != len(polygons) or any(polygons):
        raise ValueError('Expected empty control annotations')
    clips = {}
    for i, name in enumerate(names):
        clip, _, time = name.rpartition('@')
        clips.setdefault(clip, []).append((float(time), i))
    if not set(train_clips) < clips.keys() or len(set(train_clips)) != len(train_clips):
        raise ValueError('Specify distinct training recordings and leave at least one held out')
    imgs = np.memmap(controls/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),304,304,3)
    photos = {}
    for file in sorted((package/'images/train').glob('*.jpg')):
        photos.setdefault(file.name.split('.rf.')[0], file)
    if positive_limit < 1:
        raise ValueError('Expected a positive training photo limit')
    ordered = sorted(photos.values(), key=lambda p: hashlib.sha256(p.name.encode()).digest())
    positives = ordered[:positive_limit]
    if not 0 <= min_dense <= positive_limit:
        raise ValueError('Dense photo minimum must be between zero and the total limit')
    if min_dense:
        def dense(photo):
            label = package/'labels/train'/photo.with_suffix('.txt').name
            return sum(bool(line.strip()) for line in label.read_text().splitlines()) >= 8
        replaceable = [i for i, photo in enumerate(positives) if not dense(photo)]
        needed = max(0, min_dense - (len(positives) - len(replaceable)))
        additions = [photo for photo in ordered[positive_limit:] if dense(photo)][:needed]
        if len(additions) != needed:
            raise ValueError('Insufficient distinct dense parcel training photos')
        for photo, index in zip(additions, reversed(replaceable)):
            positives[index] = photo
    if len(positives) != positive_limit:
        raise ValueError(f'Expected at least {positive_limit} distinct Package-Seg training sources')
    output.mkdir()
    images, labels = output/'images', output/'labels'
    images.mkdir()
    labels.mkdir()
    for photo in positives:
        shutil.copyfile(photo, images/photo.name)
        shutil.copyfile(package/'labels/train'/photo.with_suffix('.txt').name, labels/photo.with_suffix('.txt').name)
    selected = []
    for clip in train_clips:
        frames = sorted(clips[clip])
        for offset in np.linspace(0,len(frames)-1,min(16,len(frames)),dtype=int):
            _, i = frames[offset]
            name = f'empty-{i:04d}'
            Image.fromarray(imgs[i]).save(images/(name+'.png'))
            (labels/(name+'.txt')).write_text('')
            selected.append(names[i])
    (output/'data.yaml').write_text(f'path: {output.resolve()}\ntrain: images\nval: images\nnames: [parcel]\n')
    (output/'sources.json').write_text(json.dumps(dict(positive=[p.name for p in positives], empty=selected,
                                    heldOutClips=sorted(clips.keys()-set(train_clips))), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('package','controls','output'):
        parser.add_argument(key,type=Path)
    parser.add_argument('train_clips',nargs='+')
    parser.add_argument('--positive-limit', type=int, default=96)
    parser.add_argument('--min-dense', type=int, default=0,
                        help='Minimum number of training photos with eight or more parcel labels')
    prepare(**vars(parser.parse_args()))
