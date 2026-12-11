"""Audit supplemental instance masks that agree under horizontal reflection."""
import argparse
from contextlib import nullcontext
from zipfile import ZipFile

import cv2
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


def frame_proposals(model, image, tiles, input_size=320):
    height, width = image.shape[:2]
    side = round(width * 192/304) if tiles else width
    origins = [(x, y) for y in sorted({0, height-side}) for x in sorted({0, width-side})]
    views = []
    for x, y in origins:
        crop = image[y:y+side, x:x+side]
        views.extend(np.ascontiguousarray(view[..., ::-1]) for view in (crop, crop[:, ::-1]))
    results = model.predict(views, imgsz=input_size, conf=.5, retina_masks=True, device='cpu', verbose=False)
    candidates = []
    for (x, y), a, b in zip(origins, results[::2], results[1::2], strict=True):
        for score, mask in proposals(predictions(a, False), predictions(b, True)):
            if tiles:
                # A cut through an object can produce a confident but incomplete instance.
                if ((x and mask[:, 0].any()) or (y and mask[0].any())
                        or (x+side < width and mask[:, -1].any())
                        or (y+side < height and mask[-1].any())):
                    continue
                full = np.zeros((height, width), dtype=bool)
                full[y:y+side, x:x+side] = mask
                mask = full
            candidates.append((score, mask))
    return sorted(candidates, key=lambda pair: pair[0], reverse=True)


def small_scale_proposals(model, image):
    # Keep only compact instances independently recovered at both scales in both orientations.
    views = []
    for size in (640, 512):
        candidates = frame_proposals(model, image, tiles=False, input_size=size)
        small = []
        for score, mask in candidates:
            ys, xs = np.nonzero(mask)
            if xs.size and (xs.max()-xs.min()+1)*(ys.max()-ys.min()+1) < 900:
                small.append((mask, score))
        views.append(small)
    return proposals(*views)


def export(weights, dataset, output, tiles=False, native_archive=None, small_scales=False):
    if small_scales and (tiles or native_archive):
        raise ValueError("Small scales require the 304px full-frame input")
    model = load_model(weights)
    names = json.loads((dataset / 'names.json').read_text())
    images = np.memmap(dataset / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with (ZipFile(native_archive) if native_archive else nullcontext()) as archive, output.open('w') as stream:
        for name, image in zip(names, images):
            if archive:
                encoded = np.frombuffer(archive.read(name), dtype=np.uint8)
                bgr = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
                if bgr is None or bgr.shape != (640, 640, 3):
                    raise ValueError(f'Unexpected Package-Seg image: {name}')
                image = bgr[:, :, ::-1]
            candidates = (small_scale_proposals(model, image) if small_scales else
                          frame_proposals(model, image, tiles, input_size=640 if archive else 320))
            extra = []
            for score, mask in candidates:
                if archive:
                    mask = cv2.resize(mask.astype(np.uint8), (304, 304),
                                      interpolation=cv2.INTER_NEAREST_EXACT).astype(bool)
                runs = encode_instances(mask[None], np.array([score]))[0]
                extra.append(dict(score=score, runs=runs))
            stream.write(json.dumps(dict(image=name, extra=extra)) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('weights', 'dataset', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--tiles', action='store_true', help='Process four overlapping 192-pixel crops')
    parser.add_argument('--native-archive', type=Path, help='Use original 640px Package-Seg JPEGs')
    parser.add_argument('--small-scales', action='store_true',
                        help='Check compact masks at 512 and 640 pixels in both orientations')
    export(**vars(parser.parse_args()))
