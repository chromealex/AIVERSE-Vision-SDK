"""Append disjoint low-score parcel masks corroborated by another native view."""
import argparse
import json
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from reflected_parcels import unpack
from tiled_parcels import combine


def supported(mask, owners, areas):
    intersections = np.bincount(owners[mask], minlength=len(areas))[1:]
    unions = mask.sum() + areas[1:] - intersections
    return np.any((intersections > 0) & (intersections >= .65 * unions))


def corroborate(original, weak, witnesses):
    weak_map = unpack(weak, 'original')
    maps = [unpack(frame, 'original') for frame in witnesses]
    stats = [(owners, np.bincount(owners.ravel())) for owners in maps]
    occupied = unpack(original, 'original')
    additions = []
    for owner, box in enumerate(weak['objects'], 1):
        mask = weak_map == owner
        if not mask.any() or occupied[mask].any():
            continue
        if any(supported(mask, owners, areas) for owners, areas in stats):
            additions.append((box, np.flatnonzero(mask)))
    return combine(original, additions)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('weak', type=Path)
    parser.add_argument('witnesses', type=Path, nargs='+')
    args = parser.parse_args()
    with ExitStack() as stack:
        streams = [stack.enter_context(path.open()) for path in
                   (args.original, args.weak, *args.witnesses)]
        for lines in zip(*streams, strict=True):
            original, weak, *witnesses = map(json.loads, lines)
            print(json.dumps(corroborate(original, weak, witnesses), separators=(',', ':')))
