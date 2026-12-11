"""Offline native parcel replay on a full frame and overlapping enlarged crops."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from reflected_parcels import SIDE, unpack


def views(image):
    yield image, 0, 0, SIDE
    for size in (208, 240):
        for y in (0, SIDE - size):
            for x in (0, SIDE - size):
                crop = image.crop((x, y, x + size, y + size))
                yield crop.resize((SIDE, SIDE), Image.Resampling.BILINEAR), x, y, size


def candidates(result, x, y, size):
    local = Image.fromarray(unpack(result, 'original')).resize((size, size), Image.Resampling.NEAREST)
    labels = np.asarray(local)
    for owner in range(1, len(result['objects']) + 1):
        ys, xs = np.nonzero(labels == owner)
        if not len(xs):
            continue
        left, right = int(xs.min()), int(xs.max()+1)
        top, bottom = int(ys.min()), int(ys.max()+1)
        # Discard fragments at artificial crop boundaries.
        if ((x and left < 2) or (y and top < 2) or
                (x+size < SIDE and right > size-2) or (y+size < SIDE and bottom > size-2)):
            continue
        yield [x+left, y+top, right-left, bottom-top], (ys+y)*SIDE + xs+x


def adjacent(pixels, occupied):
    ys, xs = np.divmod(pixels, SIDE)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            y, x = ys + dy, xs + dx
            valid = (y >= 0) & (y < SIDE) & (x >= 0) & (x < SIDE)
            if np.any(occupied[y[valid] * SIDE + x[valid]]):
                return True
    return False


def combine(original, additions, witnesses=None, *, require_neighbor=False):
    labels = unpack(original, 'original').ravel()
    original_pixels = labels != 0 if require_neighbor else None
    boxes = list(original['objects'])
    for box, pixels in additions:
        if np.any(labels[pixels]):
            continue
        if require_neighbor and not adjacent(pixels, original_pixels):
            continue
        if witnesses is not None:
            for _, other in witnesses:
                overlap = np.intersect1d(pixels, other, assume_unique=True).size
                if overlap >= .65 * (len(pixels) + len(other) - overlap):
                    break
            else:
                continue
        boxes.append(box)
        labels[pixels] = len(boxes)
    edges = np.r_[0, np.flatnonzero(labels[1:] != labels[:-1])+1, labels.size]
    runs = [[int(a), int(b-a), int(labels[a])] for a,b in zip(edges, edges[1:]) if labels[a]]
    return dict(objects=boxes, maskRuns=runs)


def tile_frames(binary, source, *, workers=1):
    count, partial = divmod(source.stat().st_size, SIDE*SIDE*3)
    if not count or partial:
        raise ValueError('Expected complete RGB frames')
    frames = np.memmap(source, mode='r', dtype=np.uint8, shape=(count, SIDE, SIDE, 3))
    command = [binary.resolve()]
    if workers != 1:
        command.extend(['--workers', str(workers)])
    for frame in frames:
        crops = list(views(Image.fromarray(frame)))
        payload = b''.join(image.tobytes() for image, *_ in crops)
        rows = subprocess.check_output(command, input=payload).splitlines()
        proposals = {208: [], 240: []}
        for (_, x, y, size), line in zip(crops, rows, strict=True):
            result = json.loads(line)
            if size == SIDE:
                original = result
            else:
                proposals[size].extend(candidates(result, x, y, size))
        yield original, proposals


def replay(binary, source, output):
    output.mkdir(exist_ok=False)
    with (output/'tiles.jsonl').open('w') as tiles, (output/'confirmed.jsonl').open('w') as confirmed, \
            (output/'neighbors.jsonl').open('w') as neighbors:
        for original, proposals in tile_frames(binary, source):
            for dest, witness, require_neighbor in ((tiles, None, False), (confirmed, proposals[240], False),
                                                    (neighbors, proposals[240], True)):
                row = combine(original, proposals[208], witness, require_neighbor=require_neighbor)
                print(json.dumps(row, separators=(',', ':')), file=dest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('binary', 'source', 'output'):
        parser.add_argument(key, type=Path)
    replay(**vars(parser.parse_args()))
