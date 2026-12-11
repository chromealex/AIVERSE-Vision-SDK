"""Fit a masked-crop parcel classifier on LSCD photos and test on separate videos."""
import argparse
from collections import defaultdict
import hashlib
from itertools import chain
import json
import random
from zipfile import ZipFile
from pathlib import Path

import cv2
import numpy as np
import torch
from ultralytics import FastSAM, YOLO

from carton_support_controls import control_images, evaluate
from carton_visible_mask_audit import audit, compare
from parcel_baggage_check import features


def crop_vectors(backbone, image, masks, *, context=False):
    patches, surroundings = [], []
    for mask in masks:
        x, y, w, h = cv2.boundingRect(mask.astype(np.uint8))
        if not w or not h:
            raise ValueError('Expected a nonempty proposal')
        region = np.s_[y:y+h, x:x+w]
        masked = np.where(mask[region][:, :, None], image[region], np.uint8(114))
        patches.append(cv2.resize(masked, (96, 96))[:, :, ::-1].copy())
        if context:
            dx, dy = max(1, round(w * .25)), max(1, round(h * .25))
            surrounding = image[max(0, y-dy):y+h+dy, max(0, x-dx):x+w+dx]
            surroundings.append(cv2.resize(surrounding, (96, 96))[:, :, ::-1].copy())
    masked_features = features(backbone, patches)
    if not context:
        return masked_features
    combined = torch.cat((masked_features, features(backbone, surroundings)), dim=1)
    return torch.nn.functional.normalize(combined)


def lscd_examples(photos):
    labels = json.loads((photos / 'instances_train2017.json').read_text())
    if [c['name'] for c in labels['categories']] != ['Carton']:
        raise ValueError('Expected single-category LSCD training annotations')
    objects = defaultdict(list)
    for annotation in labels['annotations']:
        objects[annotation['image_id']].append(annotation['segmentation'])
    for item in labels['images']:
        path = photos / 'images' / item['file_name']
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
        yield path.name, image, refs


def package_examples(archive):
    with ZipFile(archive) as source:
        photos = sorted(n for n in source.namelist() if n.startswith('images/') and n.endswith('.jpg'))
        def group(name):
            return Path(name).name.split('.rf.')[0]
        used = {group(n) for n in photos if not n.startswith('images/train/')}
        train = [n for n in photos if n.startswith('images/train/')]
        random.Random(2612).shuffle(train)
        count = 0
        for name in train:
            if group(name) in used:
                continue
            used.add(group(name))
            image = cv2.imdecode(np.frombuffer(source.read(name), np.uint8), cv2.IMREAD_COLOR)
            image = cv2.resize(image, (304, 304), interpolation=cv2.INTER_AREA)
            masks = []
            for line in source.read(name.replace('images/', 'labels/')[:-3] + 'txt').splitlines():
                category, *coords = line.split()
                if int(category) != 0:
                    raise ValueError('Expected package labels')
                points = np.rint(np.array(coords, float).reshape(-1, 2) * 304).astype(np.int32)
                mask = np.zeros((304, 304), np.uint8)
                cv2.fillPoly(mask, [points], 1)
                masks.append(mask.astype(bool))
            yield name, image, masks
            count += 1
            if count == 256:
                break


def mined_background(sam, backbone, replay, source, teacher, context):
    head = torch.load(teacher, map_location='cpu', weights_only=True)
    if head.get('context', False) != context:
        raise ValueError('Mining and training must use the same crop features')
    rows = []
    for name, image in control_images(replay):
        if name != source:
            continue
        result, = sam.predict(image, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
        if result.masks is None:
            continue
        masks = [m for m in result.masks.data.cpu().numpy() > .5 if m.any()]
        if masks:
            embeddings = crop_vectors(backbone, image, masks, context=context)
            accepted = embeddings @ head['w'] + head['b'] >= 0
            rows.extend(embeddings[accepted])
    if not rows:
        raise ValueError('No false positives found in the selected negative recording')
    return torch.stack(rows)


def fit(args, backbone):
    sam = FastSAM(args.sam)
    vectors, classes, files = [], [], []
    sources = []
    if args.command in ('fit', 'fit-mixed'):
        sources.append(lscd_examples(args.photos))
    if args.command in ('fit-packages', 'fit-mixed'):
        sources.append(package_examples(args.archive))
    examples = chain.from_iterable(sources)
    for name, image, refs in examples:
        result, = sam.predict(image, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
        files.append(name)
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
            vectors.append(crop_vectors(backbone, image, selected, context=args.context))
    if not vectors:
        raise ValueError('No labeled training proposals')
    x, y = torch.cat(vectors), torch.tensor(classes)
    positives = int(y.sum())
    if not 0 < positives < len(y):
        raise ValueError('Both positive and negative training masks are required')
    negative_source = None
    mined_count = 0
    sample_weights = torch.ones_like(y)
    if getattr(args, 'mine', None):
        teacher, replay, negative_source = args.mine
        hard = mined_background(sam, backbone, Path(replay), negative_source, teacher, args.context)
        mined_count = len(hard)
        # New hard negatives contribute one tenth of the original total example weight.
        sample_weights = torch.cat((sample_weights, torch.full((len(hard),), .1*len(y)/len(hard))))
        x = torch.cat((x, hard))
        y = torch.cat((y, torch.zeros(len(hard))))
    w, b = torch.zeros(x.shape[1], requires_grad=True), torch.zeros((), requires_grad=True)
    opt = torch.optim.LBFGS([w, b], max_iter=100, line_search_fn='strong_wolfe')
    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits(x @ w + b, y, weight=sample_weights) + .0001 * w.square().sum()
        loss.backward()
        return loss
    opt.step(closure)
    torch.save(dict(w=w.detach(), b=b.detach(), context=args.context, images=files, positives=positives, negatives=len(y)-positives,
                    negative_source=negative_source, mined_count=mined_count),
               args.head)


def score_replay(replay, weights, select, *, sorting=False):
    names = json.loads((replay / 'names.json').read_text())
    polygons = json.loads((replay / 'polygons.json').read_text())
    if sorting:
        manifest = json.loads(Path(__file__).with_name('sorting-polygons.json').read_text())
        expected = {f"{clip['file']}#{frame}": outline for clip in manifest['clips']
                    for frame, outline in clip['frames'].items()}
        if len(set(names)) != len(names) or set(names) != set(expected) or polygons != [expected[n] for n in names]:
            raise ValueError('Sorting frames and outlines must match the annotated recordings')
    frames = np.memmap(replay / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    model = FastSAM(weights)
    groups = set()
    totals = {}
    for name, rgb, outlines in zip(names, frames, polygons, strict=True):
        if not sorting and not name.startswith('images/test/'):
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
        for stage, masks in [('raw', proposals), ('selected', select(image, proposals))]:
            row = compare(masks, refs, by_area=True, touching=True)
            total = totals.setdefault(stage, dict(images=0, matched=0, cartons=0, proposals=0,
                                                 touching_pairs=0, both_matched=0, area={}))
            total['images'] += 1
            for key in ('matched', 'cartons', 'proposals', 'touching_pairs', 'both_matched'):
                total[key] += row[key]
            for label, counts in row['area'].items():
                band = total['area'].setdefault(label, dict(references=0, matched=0))
                for key, value in counts.items():
                    band[key] += value
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sam', 'backbone', 'head'):
        parser.add_argument(name, type=Path)
    parser.set_defaults(context=False)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('fit').add_argument('photos', type=Path)
    sub.add_parser('fit-packages').add_argument('archive', type=Path)
    mixed = sub.add_parser('fit-mixed', help='Fit the same classifier on both training sets')
    mixed.add_argument('--context', action='store_true', help='Include an unmasked crop with 25% padding per side')
    mixed.add_argument('--mine', nargs=3, metavar=('TEACHER', 'CONTROL_REPLAY', 'SOURCE'),
                       help='Add false positives from one parcel-free training recording')
    mixed.add_argument('photos', type=Path)
    mixed.add_argument('archive', type=Path)
    check = sub.add_parser('check')
    check.add_argument('video', type=Path)
    check.add_argument('controls', type=Path)
    check.add_argument('--review', type=Path, help='Save annotated and predicted moving-carton masks side by side')
    sub.add_parser('packages').add_argument('replay', type=Path)
    sub.add_parser('sorting').add_argument('replay', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(3)
    backbone = YOLO(args.backbone).model.cpu().eval()
    if args.command in ('fit', 'fit-packages', 'fit-mixed'):
        fit(args, backbone)
        return
    head = torch.load(args.head, map_location='cpu', weights_only=True)
    def select(image, proposals):
        masks = [p for p in proposals if p.any()]
        if not masks:
            return []
        vectors = crop_vectors(backbone, image, masks, context=head.get('context', False))
        logits = vectors @ head['w'] + head['b']
        return [mask for mask, logit in zip(masks, logits, strict=True) if logit >= 0]
    if args.command in ('packages', 'sorting'):
        print(json.dumps(score_replay(args.replay, args.sam, select, sorting=args.command == 'sorting'), indent=2))
        return
    print(json.dumps(dict(cartons=audit(args.video, args.sam, 'fastsam', crop_filter=select, review=args.review),
                          controls=evaluate(args.controls, args.sam, crop_filter=select, exclude=head.get('negative_source')),
                          training={k: head[k] for k in ('images', 'positives', 'negatives', 'negative_source', 'mined_count') if k in head},
                          weights={k: hashlib.sha256(getattr(args,k).read_bytes()).hexdigest()
                                   for k in ('sam', 'backbone', 'head')}), indent=2))


if __name__ == '__main__':
    main()
