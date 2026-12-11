"""Measure reference coverage of unfiltered FastSAM proposals on prepared Package-Seg images."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
from ultralytics import FastSAM, YOLO

from moving_carton_masks import segment


def raster(polygon):
    # Evaluate membership at pixel centres, as in belts/mask-metrics.cjs.
    xy = np.asarray(polygon).reshape(-1, 2)
    x, y = xy.T
    u, v = np.roll(x, 1), np.roll(y, 1)
    mask = np.zeros((304, 304), np.uint8)
    for row in range(max(0, int(y.min())), min(304, int(y.max()) + 1)):
        line = row + .5
        use = (y > line) != (v > line)
        cuts = np.sort(x[use] + (line-y[use]) * (u[use]-x[use]) / (v[use]-y[use]))
        for left, right in np.ceil(cuts - .5).astype(int).reshape(-1, 2):
            mask[row, max(0, left):max(0, min(304, right))] = 1
    return mask


def proposals(model, rgb, image_size, square, tiles):
    views = [(0, 0, 304)]
    if tiles:
        views.extend((x, y, 176) for y in (0,128) for x in (0,128))
    for x, y, side in views:
        view = rgb[y:y+side, x:x+side]
        image = view if square else cv2.resize(view, (360,202), interpolation=cv2.INTER_AREA)
        for visible, _ in segment(model, np.ascontiguousarray(image[...,::-1]), image_size):
            local = cv2.resize(visible.astype(np.uint8), (side,side), interpolation=cv2.INTER_NEAREST_EXACT)
            field = np.zeros((304,304), np.uint8)
            field[y:y+side, x:x+side] = local
            yield field


def native_proposals(model, archive, name, image_size):
    encoded = np.frombuffer(archive.read(name), dtype=np.uint8)
    bgr = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f'Could not decode {name}')
    for mask, _ in segment(model, bgr, image_size):
        yield cv2.resize(mask.astype(np.uint8), (304,304), interpolation=cv2.INTER_NEAREST_EXACT)


def evaluate(dataset, weights, image_size, square, tiles, archive=None, parcel=False, details=None):
    if archive and (square or tiles):
        raise ValueError("Original JPEG mode uses a single native-aspect view")
    names = json.loads((dataset/'names.json').read_text())
    polygons = json.loads((dataset/'polygons.json').read_text())
    if not names or not all(n.startswith(('images/val/', 'images/test/')) for n in names):
        raise ValueError('Expected held-out Package-Seg images')
    images = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),304,304,3)
    model = YOLO(str(weights)) if parcel else FastSAM(str(weights))
    if parcel and (model.task != 'segment' or len(model.names) != 1):
        raise ValueError('Expected single-category parcel segmentation weights')
    records = []
    references = covered = proposal_count = small = small_covered = 0
    source_context = ZipFile(archive) if archive else nullcontext()
    with source_context as source:
        for name, rgb, parts in zip(names, images, polygons, strict=True):
            refs = [raster(p) for p in parts]
            areas = np.array([cv2.countNonZero(ref) for ref in refs])
            best = np.zeros(len(refs))
            if source is None:
                candidates = proposals(model, rgb, image_size, square, tiles)
            else:
                candidates = native_proposals(model, source, name, image_size)
            for mask in candidates:
                area = cv2.countNonZero(mask)
                overlap = np.array([cv2.countNonZero(cv2.bitwise_and(mask, ref)) for ref in refs])
                best = np.maximum(best, overlap / np.maximum(1, area + areas - overlap))
                proposal_count += 1
            if details is not None:
                records.append(dict(image=name, bestIoU=best.tolist(), areas=areas.tolist()))
            found = best >= .5
            small_refs = areas < .01 * 304**2
            covered += int(found.sum())
            small_covered += int((small_refs & found).sum())
            references += len(refs)
            small += int(small_refs.sum())
    if details is not None:
        with details.open('x') as out:
            json.dump(records, out, allow_nan=False)
    return dict(frames=len(names), proposals=proposal_count, references=references,
                covered=covered, small=small, smallCovered=small_covered)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('--image-size', type=int, choices=(640,960), default=640)
    parser.add_argument('--archive', type=Path, help='Segment the original Package-Seg JPEG at its native aspect ratio')
    parser.add_argument('--parcel', action='store_true', help='Evaluate a specialized single-category segmentation model')
    parser.add_argument('--details', type=Path, help='Save best proposal IoU per reference for paired comparisons')
    parser.add_argument('--tiles', action='store_true', help='Add four overlapping 176-square views')
    parser.add_argument('--square', action='store_true', help='Keep the prepared 304-square raster')
    print(json.dumps(evaluate(**vars(parser.parse_args()))))
