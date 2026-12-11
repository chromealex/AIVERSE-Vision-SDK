"""Fit a masked-crop parcel classifier on LSCD photos and test on separate videos."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from ultralytics import FastSAM, YOLO

from carton_support_controls import evaluate
from carton_visible_mask_audit import audit, compare
from parcel_baggage_check import features


def crop_vectors(backbone, image, masks):
    patches = []
    for mask in masks:
        x, y, w, h = cv2.boundingRect(mask.astype(np.uint8))
        if not w or not h:
            raise ValueError('Expected a nonempty proposal')
        region = np.s_[y:y+h, x:x+w]
        masked = np.where(mask[region][:, :, None], image[region], np.uint8(114))
        patches.append(cv2.resize(masked, (96, 96))[:, :, ::-1].copy())
    return features(backbone, patches)


def fit(args, backbone):
    labels = json.loads((args.photos / 'instances_train2017.json').read_text())
    if [c['name'] for c in labels['categories']] != ['Carton']:
        raise ValueError('Expected single-category LSCD training annotations')
    objects = defaultdict(list)
    for annotation in labels['annotations']:
        objects[annotation['image_id']].append(annotation['segmentation'])
    sam = FastSAM(args.sam)
    vectors, classes, files = [], [], []
    for item in labels['images']:
        path = args.photos / 'images' / item['file_name']
        if not path.is_file():
            continue
        image = cv2.imread(str(path))
        if image is None or image.shape[:2] != (item['height'], item['width']):
            raise ValueError(f'Photo and annotation dimensions differ: {path.name}')
        image = cv2.resize(image, (304, 304), interpolation=cv2.INTER_AREA)
        refs = []
        for components in objects[item['id']]:
            ref = np.zeros((304, 304), np.uint8)
            for polygon in components:
                points = np.array(polygon).reshape(-1, 2) * [304/item['width'], 304/item['height']]
                cv2.fillPoly(ref, [np.rint(points).astype(np.int32)], 1)
            refs.append(ref.astype(bool))
        result, = sam.predict(image, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
        files.append(path.name)
        if result.masks is None:
            continue
        selected = []
        for mask in result.masks.data.cpu().numpy() > .5:
            if not mask.any():
                continue
            overlap = max((np.count_nonzero(mask & ref) / np.count_nonzero(mask | ref) for ref in refs), default=0.)
            if overlap >= .5 or overlap <= .2:
                selected.append(mask)
                classes.append(float(overlap >= .5))
        if selected:
            vectors.append(crop_vectors(backbone, image, selected))
    if not vectors:
        raise ValueError('No labeled training proposals')
    x, y = torch.cat(vectors), torch.tensor(classes)
    positives = int(y.sum())
    if not 0 < positives < len(y):
        raise ValueError('Both positive and negative training masks are required')
    w, b = torch.zeros(x.shape[1], requires_grad=True), torch.zeros((), requires_grad=True)
    opt = torch.optim.LBFGS([w, b], max_iter=100, line_search_fn='strong_wolfe')
    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits(x @ w + b, y) + .0001 * w.square().sum()
        loss.backward()
        return loss
    opt.step(closure)
    torch.save(dict(w=w.detach(), b=b.detach(), images=files, positives=positives, negatives=len(y)-positives),
               args.head)


def score_packages(replay, weights, select):
    names = json.loads((replay / 'names.json').read_text())
    polygons = json.loads((replay / 'polygons.json').read_text())
    frames = np.memmap(replay / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    model = FastSAM(weights)
    groups = set()
    totals = dict(images=0, matched=0, cartons=0, proposals=0)
    for name, rgb, outlines in zip(names, frames, polygons, strict=True):
        if not name.startswith('images/test/'):
            raise ValueError('Expected Package-Seg test images')
        group = name.split('.rf.')[0]
        if group in groups:
            continue
        groups.add(group)
        image = np.ascontiguousarray(rgb[:, :, ::-1])
        result, = model.predict(image, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
        proposals = [] if result.masks is None else result.masks.data.cpu().numpy() > .5
        refs = []
        for outline in outlines:
            ref = np.zeros((304, 304), np.uint8)
            cv2.fillPoly(ref, [np.rint(outline).astype(np.int32).reshape(-1, 2)], 1)
            refs.append(ref.astype(bool))
        row = compare(select(image, proposals), refs)
        totals['images'] += 1
        for key in ('matched', 'cartons', 'proposals'):
            totals[key] += row[key]
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sam', 'backbone', 'head'):
        parser.add_argument(name, type=Path)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('fit').add_argument('photos', type=Path)
    check = sub.add_parser('check')
    check.add_argument('video', type=Path)
    check.add_argument('controls', type=Path)
    sub.add_parser('packages').add_argument('replay', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(3)
    backbone = YOLO(args.backbone).model.cpu().eval()
    if args.command == 'fit':
        fit(args, backbone)
        return
    head = torch.load(args.head, map_location='cpu', weights_only=True)
    def select(image, proposals):
        masks = [p for p in proposals if p.any()]
        if not masks:
            return []
        logits = crop_vectors(backbone, image, masks) @ head['w'] + head['b']
        return [mask for mask, logit in zip(masks, logits, strict=True) if logit >= 0]
    if args.command == 'packages':
        print(json.dumps(score_packages(args.replay, args.sam, select), indent=2))
        return
    print(json.dumps(dict(cartons=audit(args.video, args.sam, 'fastsam', crop_filter=select),
                          controls=evaluate(args.controls, args.sam, crop_filter=select),
                          training={k: head[k] for k in ('images', 'positives', 'negatives')},
                          weights={k: hashlib.sha256(getattr(args,k).read_bytes()).hexdigest()
                                   for k in ('sam', 'backbone', 'head')}), indent=2))


if __name__ == '__main__':
    main()
