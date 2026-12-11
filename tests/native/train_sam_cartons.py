"""Fit an appearance filter on FastSAM proposals from Package-Seg training images and equipment."""
import argparse
import json
from pathlib import Path
import random
from zipfile import ZipFile

import cv2
import numpy as np
import torch
from ultralytics import FastSAM

from parcel_shape_verifier import classifier, features, spatial_features, scorer, PrototypeFeatures
from slam_localization import iou


def collect(sam, image, labels, vectors, targets, describe, reference_masks=None):
    result, = sam.predict(image, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
    if result.masks is None:
        return
    for field in result.masks.data.cpu().numpy():
        mask = np.uint8(field > .5)
        if mask.sum() < 40:
            continue
        if reference_masks is None:
            box = cv2.boundingRect(mask)
            best = max((iou(box, other) for other in labels), default=0)
        else:
            area = cv2.countNonZero(mask)
            best = 0.
            for reference, ref_area in reference_masks:
                intersection = cv2.countNonZero(cv2.bitwise_and(mask, reference))
                best = max(best, intersection / (area + ref_area - intersection))
        if .25 < best < .5:
            continue
        vectors.append(describe(image[..., ::-1], mask))
        targets.append(float(best >= .5))


def collect_photo(sam, photo, annotation, vectors, targets, describe, mask_labels=False):
    image = cv2.resize(photo, (360,202), interpolation=cv2.INTER_AREA)
    labels = []
    reference_masks = [] if mask_labels else None
    for line in annotation.splitlines():
        xy = np.array(line.split()[1:], dtype=float).reshape(-1,2) * [360,202]
        if mask_labels:
            reference = np.zeros(image.shape[:2], dtype=np.uint8)
            cv2.fillPoly(reference, [np.rint(xy * 256).astype(np.int32)], 1, shift=8)
            reference_masks.append((reference, cv2.countNonZero(reference)))
            continue
        left, top = xy.min(0)
        w, h = xy.max(0) - xy.min(0)
        labels.append((left,top,w,h))
    collect(sam, image, labels, vectors, targets, describe, reference_masks)


def hard_negatives(sam, directory, checkpoint, describe):
    predictor = scorer(checkpoint, sam)
    if predictor.features is not describe and not (
            isinstance(describe, PrototypeFeatures) and isinstance(predictor.features, PrototypeFeatures)):
        raise ValueError('Mining checkpoint uses a different feature representation')
    names = json.loads((directory/'names.json').read_text())
    refs = json.loads((directory/'polygons.json').read_text())
    if not names or len(refs) != len(names) or any(refs):
        raise ValueError('Expected aligned parcel-free control frames')
    images = np.memmap(directory/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),304,304,3)
    # Exclude Conveyor.webm to keep the empty conveyor evaluation source out of training.
    sources = {'Heathrow.ogv', 'Krispy_Kreme.ogv', 'Ramgoolam.webm'}
    kept = []
    for source in sorted(sources):
        indices = [i for i,name in enumerate(names) if name.rpartition('@')[0] == source]
        if not indices:
            raise ValueError(f'Missing training source: {source}')
        first = len(kept)
        for i in indices:
            batch = []
            image = cv2.resize(images[i,...,::-1], (360,202))
            collect(sam, image, [], batch, [], describe)
            if batch:
                kept.extend(v for v,p in zip(batch, predictor(batch), strict=True) if p >= .5)
        print(f'{source}: {len(indices)} frames, {len(kept)-first} false proposals')
    return kept


def train(weights, archive, equipment, output, stacked=None, spatial=False, mine=None, prototype=False, mask_labels=False):
    describe = spatial_features if spatial else features
    sam = FastSAM(str(weights))
    if prototype:
        if spatial:
            raise ValueError("Choose either spatial features or mask prototypes")
        describe = PrototypeFeatures(sam)
    vectors, targets = [], []
    with ZipFile(archive) as source:
        photos = sorted(n for n in source.namelist() if n.startswith('images/train/') and n.endswith('.jpg'))
        for name in random.Random(2612).sample(photos, 96):
            photo = cv2.imdecode(np.frombuffer(source.read(name), np.uint8), cv2.IMREAD_COLOR)
            annotation = source.read(name.replace('images/', 'labels/')[:-4]+'.txt').decode()
            collect_photo(sam, photo, annotation, vectors, targets, describe, mask_labels)
    if stacked:
        # Use the training-only LSCD subset produced by stacked-carton-train.py.
        photos = sorted((stacked/'images').glob('lscd-*.jpg'))
        if len(photos) != 128:
            raise ValueError('Expected the prepared 128-image LSCD training subset')
        for path in photos:
            annotation = (stacked/'labels'/path.with_suffix('.txt').name).read_text()
            collect_photo(sam, cv2.imread(str(path)), annotation, vectors, targets, describe, mask_labels)
    names = json.loads((equipment/'names.json').read_text())
    refs = json.loads((equipment/'polygons.json').read_text())
    if not names or len(refs) != len(names) or any(refs) or not all(
            n.startswith('Baggage_handling_system_in_operation.webm@') for n in names):
        raise ValueError('Expected the separate parcel-free baggage equipment recording')
    images = np.memmap(equipment/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),304,304,3)
    for rgb in images:
        collect(sam, cv2.resize(rgb[..., ::-1], (360,202)), [], vectors, targets, describe)
    if mine:
        negatives = hard_negatives(sam, *mine, describe)
        vectors.extend(negatives)
        targets.extend([0.] * len(negatives))
    torch.manual_seed(2612)
    x = torch.tensor(np.asarray(vectors), dtype=torch.float32)
    y = torch.tensor(targets)
    mean, scale = x.mean(0), x.std(0).clamp_min(.01)
    x = (x-mean)/scale
    net = classifier(x.shape[1])
    optimizer = torch.optim.AdamW(net.parameters(), lr=.005)
    for _ in range(150):
        loss = torch.nn.functional.binary_cross_entropy_with_logits(net(x).flatten(), y)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    with output.open('xb') as f:
        torch.save(dict(weights=net.state_dict(), mean=mean, scale=scale, spatial=spatial, prototype=prototype, mask_labels=mask_labels), f)
    print(f'{int(y.sum())} positive and {int((1-y).sum())} negative proposals')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights','archive','equipment','output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--stacked', type=Path, help='Prepared LSCD training subset')
    parser.add_argument('--spatial', action='store_true', help='Include within-mask edge and occupancy grids')
    parser.add_argument('--prototype', action='store_true', help='Pool frozen FastSAM prototype channels')
    parser.add_argument('--mask-labels', action='store_true', help='Assign training labels by instance mask IoU')
    parser.add_argument('--mine', nargs=2, type=Path, metavar=('CONTROLS', 'CHECKPOINT'))
    train(**vars(parser.parse_args()))
