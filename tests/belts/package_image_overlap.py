"""Audit cross-split decoded duplicates and shortlist near-identical Package-Seg photos."""
import argparse
from collections import defaultdict
import hashlib
from itertools import combinations
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np


def audit(archive):
    partitions = ('train', 'val', 'test')
    images = defaultdict(list)
    exact = defaultdict(list)
    with ZipFile(archive) as source:
        for name in sorted(source.namelist()):
            parts = name.split('/')
            if len(parts) != 3 or parts[0] != 'images' or parts[1] not in partitions or not name.endswith('.jpg'):
                continue
            image = cv2.imdecode(np.frombuffer(source.read(name), np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise ValueError(f'Cannot decode {name}')
            digest = hashlib.sha256(str(image.shape).encode() + image.tobytes()).hexdigest()
            exact[digest].append(name)
            small = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (32, 32), interpolation=cv2.INTER_AREA)
            views = []
            for rotation in range(4):
                view = np.rot90(small, rotation)
                for flip in (False, True):
                    pixels = np.ascontiguousarray(np.fliplr(view) if flip else view)
                    low = cv2.dct(pixels.astype(np.float32))[:8, :8].ravel()[1:]
                    fingerprint = int.from_bytes(np.packbits(low > np.median(low)).tobytes(), 'big')
                    views.append((fingerprint, pixels))
            images[parts[1]].append((name, views))
    if any(not images[p] for p in partitions):
        raise ValueError('Expected JPEG files in all three splits')
    # Use known same-stem variants to measure how often this screen misses
    # the transformations present in the archive itself.
    positive_controls = {}
    for split, rows in images.items():
        by_stem = defaultdict(list)
        for name, views in rows:
            by_stem[Path(name).name.split('.rf.')[0]].append(views)
        tested = detected = 0
        for group in by_stem.values():
            for left, right in combinations(group, 2):
                tested += 1
                detected += min((fp ^ right[0][0]).bit_count() for fp, _ in left) <= 8
        positive_controls[split] = dict(tested=tested, shortlisted=detected)
    summary = {}
    for a, b in combinations(partitions, 2):
        pairs = []
        for left, views in images[a]:
            for right, other in images[b]:
                key, reference = other[0]
                distances = [(key ^ fp).bit_count() for fp, _ in views]
                if min(distances) > 8:
                    continue
                choices = []
                for i, distance in enumerate(distances):
                    if distance <= 8:
                        rmse = float(np.sqrt(np.mean((reference.astype(float)-views[i][1])**2)))
                        choices.append((rmse, distance, i))
                rmse, distance, i = min(choices)
                pairs.append(dict(left=left, right=right, rmse=round(rmse, 3), hamming=distance,
                                  rot90=i//2, flip=bool(i%2)))
        pairs.sort(key=lambda pair: pair['rmse'])
        summary[f'{a}-{b}'] = dict(compared=len(images[a])*len(images[b]),
                                    shortlisted=len(pairs), closest=pairs[:5])
    return dict(counts={p:len(images[p]) for p in partitions}, comparisons=summary, sameStemControls=positive_controls,
                decodedDuplicates=[names for names in exact.values() if len({n.split('/')[1] for n in names})>1])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    print(json.dumps(audit(parser.parse_args().archive), indent=2))
