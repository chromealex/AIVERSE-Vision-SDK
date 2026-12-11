"""Emit Studio-compatible parcel proposals and exact mask runs from a trained checkpoint."""
import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'belts'))
with redirect_stdout(sys.stderr):
    from parcel_instance_masks import load_model, scored_batch


def replay(weights):
    with redirect_stdout(sys.stderr):
        model = load_model(weights)
    size = 304
    while raw := sys.stdin.buffer.read(size * size * 3):
        rgb = np.frombuffer(raw, np.uint8).reshape(size, size, 3)
        with redirect_stdout(sys.stderr):
            (coords, masks, _), = scored_batch(model, [np.ascontiguousarray(rgb[..., ::-1])],
                                               'cpu', image_size=640, confidence_threshold=.45)
        boxes = []
        for left, top, right, bottom in coords:
            x, y = np.clip(np.floor([left, top]), 0, size - 1).astype(int).tolist()
            r, b = np.clip(np.ceil([right, bottom]), [x + 1, y + 1], size).astype(int).tolist()
            boxes.append([x, y, r-x, b-y])
        runs = sorted([s,n,owner] for owner, mask in enumerate(masks, 1)
                      for s,n in zip(mask[::2], mask[1::2]))
        print(json.dumps(dict(objects=boxes, maskRuns=runs), separators=(',', ':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    replay(parser.parse_args().weights)
