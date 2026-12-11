"""Audit supplemental instance masks that agree under horizontal reflection."""
import argparse
import json
from pathlib import Path

import numpy as np
from parcel_instance_masks import encode_instances, load_model


def predictions(result, flip):
    if not len(result.boxes):
        return []
    masks = result.masks.data.cpu().numpy().astype(bool)
    scores = result.boxes.conf.cpu().numpy()
    return [(mask[:, ::-1] if flip else mask, float(score)) for mask, score in zip(masks, scores)]


def proposals(original, reflected):
    pairs = []
    for i, (a, score_a) in enumerate(original):
        for j, (b, score_b) in enumerate(reflected):
            iou = np.count_nonzero(a & b) / max(1, np.count_nonzero(a | b))
            if iou >= .65:
                pairs.append((iou, i, j, min(score_a, score_b)))
    used_a, used_b = set(), set()
    paired = []
    for _, i, j, score in sorted(pairs, reverse=True):
        if i not in used_a and j not in used_b:
            used_a.add(i)
            used_b.add(j)
            paired.append((score, original[i][0]))
    return sorted(paired, key=lambda pair: pair[0], reverse=True)


def export(weights, dataset, output):
    model = load_model(weights)
    names = json.loads((dataset / 'names.json').read_text())
    images = np.memmap(dataset / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with output.open('w') as stream:
        for name, image in zip(names, images):
            views = [np.ascontiguousarray(view[..., ::-1]) for view in (image, image[:, ::-1])]
            a, b = model.predict(views, imgsz=320, conf=.5, retina_masks=True, device='cpu', verbose=False)
            candidates = proposals(predictions(a, False), predictions(b, True))
            extra = [dict(score=score, runs=encode_instances(mask[None], np.array([score]))[0])
                     for score, mask in candidates]
            stream.write(json.dumps(dict(image=name, extra=extra)) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('weights', 'dataset', 'output'):
        parser.add_argument(name, type=Path)
    export(**vars(parser.parse_args()))
