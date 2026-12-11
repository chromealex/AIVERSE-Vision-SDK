"""Evaluate additional native masks from reflected inputs, in original pixel coordinates."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

SIDE = 304


def transform(array, view):
    if view == 'horizontal':
        return array[:, ::-1]
    if view == 'vertical':
        return array[::-1]
    return array


def unpack(frame, view):
    owners = np.zeros(SIDE * SIDE, dtype=np.int32)
    for start, length, owner in frame['maskRuns']:
        owners[start:start+length] = owner
    return transform(owners.reshape(SIDE, SIDE), view)


def merge(original, horizontal, vertical=None):
    owners = unpack(original, 'original')
    reflected = unpack(horizontal, 'horizontal')
    witness = unpack(vertical, 'vertical') if vertical is not None else None
    sizes = np.bincount(witness.ravel()) if witness is not None else None
    boxes = list(original['objects'])
    for owner, (x, y, w, h) in enumerate(horizontal['objects'], 1):
        mask = reflected == owner
        if not mask.any() or owners[mask].any():
            continue
        if witness is not None:
            areas = np.bincount(witness[mask], minlength=len(sizes))[1:]
            if not np.any(areas >= .65 * (mask.sum() + sizes[1:] - areas)):
                continue
        boxes.append([SIDE-x-w, y, w, h])
        owners[mask] = len(boxes)
    flat = owners.ravel()
    edges = np.r_[0, np.flatnonzero(flat[1:] != flat[:-1])+1, flat.size]
    runs = [[int(a), int(b-a), int(flat[a])] for a,b in zip(edges, edges[1:]) if flat[a]]
    return dict(objects=boxes, maskRuns=runs)


def replay(binary, source, out):
    size = SIDE * SIDE * 3
    count, partial = divmod(source.stat().st_size, size)
    if not count or partial:
        raise ValueError('Expected complete RGB frames')
    out.mkdir(exist_ok=False)
    images = np.memmap(source, mode='r', dtype=np.uint8, shape=(count, SIDE, SIDE, 3))
    with TemporaryDirectory(dir=out) as folder:
        folder = Path(folder)
        for view in ('original', 'horizontal', 'vertical'):
            rgb = source
            if view != 'original':
                rgb = folder/'view.rgb'
                with rgb.open('wb') as stream:
                    for image in images:
                        stream.write(transform(image, view).tobytes())
            with rgb.open('rb') as inp, (folder/view).open('wb') as dest:
                subprocess.run([binary.resolve()], stdin=inp, stdout=dest, check=True)
        with (folder/'original').open() as a, (folder/'horizontal').open() as b, (folder/'vertical').open() as c, \
                (out/'two.jsonl').open('w') as two, (out/'three.jsonl').open('w') as three:
            seen = 0
            for rows in zip(a,b,c,strict=True):
                frames = [json.loads(row) for row in rows]
                for stream, inputs in [(two,frames[:2]), (three,frames)]:
                    stream.write(json.dumps(merge(*inputs), separators=(',', ':'))+'\n')
                seen += 1
            if seen != count:
                raise ValueError('Incomplete native output')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('binary','source','out'):
        parser.add_argument(key, type=Path)
    replay(**vars(parser.parse_args()))
