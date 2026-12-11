"""Audit supplemental parcel proposals against overlapping masks from a second model."""
import argparse
import json
from pathlib import Path

import numpy as np
from ultralytics import YOLO

from parcel_contour_refinement import unpack


def filter_proposals(weights, dataset, proposals, output, labels, min_proposal_score):
    model = YOLO(weights)
    if model.task != 'segment':
        raise ValueError('A segmentation checkpoint is required')
    classes = [i for i, name in model.names.items() if name in labels]
    missing = set(labels) - {model.names[i] for i in classes}
    if missing:
        raise ValueError(f'Unknown labels: {sorted(missing)}')
    names = json.loads((dataset / 'names.json').read_text())
    images = np.memmap(dataset / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with proposals.open() as source, output.open('w') as destination:
        for name, rgb, line in zip(names, images, source, strict=True):
            row = json.loads(line)
            if row['image'] != name:
                raise ValueError('Frame names differ')
            items = [item for item in row['extra'] if item['score'] >= min_proposal_score]
            if items:
                result, = model.predict(np.ascontiguousarray(rgb[:, :, ::-1]), imgsz=640,
                                        retina_masks=True, conf=.25, classes=classes,
                                        device='cpu', verbose=False)
                if result.masks is not None:
                    exclusions = result.masks.data.cpu().numpy().astype(bool)
                    kept = []
                    for item in items:
                        mask = unpack(item['runs'])
                        if not any((mask & other).sum() >= .5 * (mask | other).sum()
                                   for other in exclusions):
                            kept.append(item)
                    items = kept
            destination.write(json.dumps(dict(image=name, extra=items)) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights', 'dataset', 'proposals', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--labels', nargs='+', required=True)
    parser.add_argument('--min-proposal-score', type=float, default=0)
    filter_proposals(**vars(parser.parse_args()))
