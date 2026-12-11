"""Fit a masked-crop parcel classifier on LSCD photos and test on separate videos."""
import argparse
from collections import defaultdict
from contextlib import nullcontext
from tempfile import TemporaryDirectory
import subprocess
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


def crop_vectors(backbone, image, masks, *, context=False, batch_context=False, batch_size=32):
    patches, surroundings = [], []
    src_h, src_w = masks[0].shape
    dst_h, dst_w = image.shape[:2]
    scale = (src_h, src_w) != (dst_h, dst_w)
    if scale:
        if dst_h < src_h or dst_w < src_w:
            raise ValueError('The crop image must cover at least the proposal resolution')
        xs = cv2.resize(np.arange(src_w, dtype=np.int32)[None], (dst_w, 1),
                        interpolation=cv2.INTER_NEAREST_EXACT).ravel()
        ys = cv2.resize(np.arange(src_h, dtype=np.int32)[:, None], (1, dst_h),
                        interpolation=cv2.INTER_NEAREST_EXACT).ravel()
    for mask in masks:
        x, y, w, h = cv2.boundingRect(mask.astype(np.uint8))
        if not w or not h:
            raise ValueError('Expected a nonempty proposal')
        if scale:
            # Remap only the occupied rectangle. Pixel ownership matches a full nearest-exact resize.
            x, right = np.searchsorted(xs, (x, x+w))
            y, bottom = np.searchsorted(ys, (y, y+h))
            w, h = right-x, bottom-y
            visible = mask[np.ix_(ys[y:bottom], xs[x:right])]
        else:
            visible = mask[y:y+h, x:x+w]
        masked = np.where(visible[:, :, None], image[y:y+h, x:x+w], np.uint8(114))
        patches.append(cv2.resize(masked, (96, 96))[:, :, ::-1].copy())
        if context:
            dx, dy = max(1, round(w * .25)), max(1, round(h * .25))
            surrounding = image[max(0, y-dy):y+h+dy, max(0, x-dx):x+w+dx]
            surroundings.append(cv2.resize(surrounding, (96, 96))[:, :, ::-1].copy())
    if not context:
        return features(backbone, patches, batch_size=batch_size)
    if batch_context:
        masked_features, context_features = features(backbone, patches + surroundings, batch_size=batch_size).chunk(2)
    else:
        masked_features = features(backbone, patches, batch_size=batch_size)
        context_features = features(backbone, surroundings, batch_size=batch_size)
    combined = torch.cat((masked_features, context_features), dim=1)
    return torch.nn.functional.normalize(combined)


@torch.inference_mode()
def frame_vectors(backbone, image, masks, *, context=False):
    """Pool each proposal from the same spatial feature maps of the full frame."""
    rgb = cv2.resize(image, (320, 320), interpolation=cv2.INTER_AREA)[:, :, ::-1].copy()
    activation = torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).float().div_(255)
    regions = [m.astype(np.float32) for m in masks]
    if context:
        for mask in masks:
            x, y, w, h = cv2.boundingRect(mask.astype(np.uint8))
            dx, dy = max(1, round(w*.25)), max(1, round(h*.25))
            rectangle = np.zeros(mask.shape, np.float32)
            rectangle[max(0, y-dy):y+h+dy, max(0, x-dx):x+w+dx] = 1
            regions.append(rectangle)
    pooled = []
    for index, layer in enumerate(backbone.model):
        if layer.f != -1:
            raise ValueError('Expected sequential YOLO11 encoder layers up to layer 10')
        activation = layer(activation)
        if index in (4, 6, 10):
            height, width = activation.shape[2:]
            weights = torch.from_numpy(np.stack([cv2.resize(r, (width, height), interpolation=cv2.INTER_AREA)
                                                 for r in regions])).flatten(1)
            weights /= weights.sum(1, keepdim=True).clamp_min(1e-12)
            pooled.append(weights @ activation[0].flatten(1).T)
        if index == 10:
            break
    values = torch.nn.functional.normalize(torch.cat(pooled, dim=1))
    if context:
        values = torch.nn.functional.normalize(torch.cat(values.chunk(2), dim=1))
    return values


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


def mined_background(sam, backbone, replay, source, teacher, context, shared):
    head = torch.load(teacher, map_location='cpu', weights_only=True)
    if head.get('context', False) != context or head.get('shared', False) != shared:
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
            encode = frame_vectors if shared else crop_vectors
            embeddings = encode(backbone, image, masks, context=context)
            accepted = projected_features(embeddings, head) @ head['w'] + head['b'] >= 0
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
    encode = frame_vectors if args.shared else crop_vectors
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
            vectors.append(encode(backbone, image, selected, context=args.context))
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
        hard = mined_background(sam, backbone, Path(replay), negative_source, teacher, args.context, args.shared)
        mined_count = len(hard)
        # New hard negatives contribute one tenth of the original total example weight.
        sample_weights = torch.cat((sample_weights, torch.full((len(hard),), .1*len(y)/len(hard))))
        x = torch.cat((x, hard))
        y = torch.cat((y, torch.zeros(len(hard))))
    projection = {}
    if getattr(args, 'nonlinear', False):
        # A fixed random Fourier basis adds an RBF-like similarity term to the linear head.
        generator = torch.Generator().manual_seed(2612)
        basis = torch.randn(x.shape[1], 256, generator=generator) * 4
        phase = torch.rand(256, generator=generator) * (2 * np.pi)
        projection = dict(basis=basis, phase=phase)
        x = projected_features(x, projection)
    w, b = torch.zeros(x.shape[1], requires_grad=True), torch.zeros((), requires_grad=True)
    opt = torch.optim.LBFGS([w, b], max_iter=100, line_search_fn='strong_wolfe')
    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits(x @ w + b, y, weight=sample_weights) + .0001 * w.square().sum()
        loss.backward()
        return loss
    opt.step(closure)
    torch.save(dict(**projection, w=w.detach(), b=b.detach(), context=args.context, shared=args.shared, images=files, positives=positives, negatives=len(y)-positives,
                    negative_source=negative_source, mined_count=mined_count),
               args.head)


def tiled_additions(model, image, full_masks):
    # Four overlapping views. Discard masks cut by an interior crop edge.
    masks = list(full_masks)
    areas = [np.count_nonzero(mask) for mask in masks]
    side = 384
    height, width = image.shape[:2]
    for y in (0, height-side):
        for x in (0, width-side):
            tile = image[y:y+side, x:x+side]
            result, = model.predict(tile, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
            if result.masks is None:
                continue
            for local in result.masks.data.cpu().numpy() > .5:
                if ((x and local[:, 0].any()) or (y and local[0].any()) or
                    (x+side < width and local[:, -1].any()) or (y+side < height and local[-1].any())):
                    continue
                count = np.count_nonzero(local)
                if not count:
                    continue
                for other, area in zip(masks, areas, strict=True):
                    intersection = np.count_nonzero(local & other[y:y+side, x:x+side])
                    if intersection >= .6 * (count + area - intersection):
                        break
                else:
                    candidate = np.zeros((height, width), bool)
                    candidate[y:y+side, x:x+side] = local
                    masks.append(candidate)
                    areas.append(count)
    return masks


def score_replay(replay, weights, select, *, sorting=False, originals=None, tiles=False, original_crops=False, review_dir=None):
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
        native = image
        if originals is not None:
            native = cv2.imdecode(np.frombuffer(originals.read(name), np.uint8), cv2.IMREAD_COLOR)
            if native is None or native.shape[:2] != (640, 640):
                raise ValueError(f'Expected a 640 x 640 Package-Seg original: {name}')
            if not original_crops:
                image = native
        result, = model.predict(image, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
        proposals = [] if result.masks is None else result.masks.data.cpu().numpy() > .5
        if tiles:
            proposals = tiled_additions(model, image, proposals)
        refs = []
        for outline in outlines:
            ref = np.zeros((304, 304), np.uint8)
            cv2.fillPoly(ref, [np.rint(outline).astype(np.int32).reshape(-1, 2)], 1)
            refs.append(ref.astype(bool))
        selected = select(native if original_crops else image, proposals)
        for stage, masks in [('raw', proposals), ('selected', selected)]:
            if originals is not None and not original_crops:
                # Match on the same raster as the baseline, after selecting masks at source resolution.
                masks = [cv2.resize(mask.astype(np.float32), (304, 304), interpolation=cv2.INTER_AREA) >= .5
                         for mask in masks]
            render = review_dir is not None and stage == 'selected'
            row = compare(masks, refs, by_area=True, touching=True, assignments=render)
            if render:
                from carton_sorting_review import render_sample
                sample = render_sample(image, refs, masks, name, row)
                if not cv2.imwrite(str(Path(review_dir) / f'{len(groups)-1:04d}.png'), sample):
                    raise OSError('Could not write sorting review frame')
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


def projected_features(vectors, head):
    if 'basis' not in head:
        return vectors
    fourier = torch.cos(vectors @ head['basis'] + head['phase'])
    return torch.cat((vectors, fourier * (2 / fourier.shape[1])**.5), dim=1)


def crop_selector(backbone, head, *, batch_context=False, batch_size=32):
    encode = frame_vectors if head.get('shared', False) else crop_vectors
    options = dict(batch_context=batch_context, batch_size=batch_size) if encode is crop_vectors else {}
    def select(image, proposals):
        masks = [p for p in proposals if p.any()]
        if not masks:
            return []
        vectors = encode(backbone, image, masks, context=head.get('context', False), **options)
        logits = projected_features(vectors, head) @ head['w'] + head['b']
        return [mask for mask, logit in zip(masks, logits, strict=True) if logit >= 0]
    return select


def neighbors_of_small(seeds, candidates):
    if not seeds:
        return []
    kernel = np.ones((3, 3), np.uint8)
    borders = [(mask, cv2.dilate(mask.astype(np.uint8), kernel).astype(bool) & ~mask,
                np.count_nonzero(mask)) for mask in seeds]
    neighbors = []
    for mask in candidates:
        if np.count_nonzero(mask) * 304**2 >= 64**2 * mask.size:
            continue
        for seed, border, area in borders:
            if np.count_nonzero(mask & border) >= 3 and np.count_nonzero(mask & seed) <= .1 * area:
                neighbors.append(mask)
                break
    return neighbors


def surrounding_surface(mask, detections):
    """Check if a broad concave mask surrounds two other separate detections."""
    area = np.count_nonzero(mask)
    if area < mask.size * .25:
        return False
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = np.zeros(mask.shape, np.uint8)
    cv2.fillConvexPoly(hull, cv2.convexHull(np.vstack(contours)), 1)
    if area > .85 * np.count_nonzero(hull):
        return False
    recess = hull.astype(bool) & ~mask
    enclosed = [other for other in detections if other is not mask and
                np.count_nonzero(other & recess) >= .9 * np.count_nonzero(other)]
    return any(not np.any(first & second) for i, first in enumerate(enclosed) for second in enclosed[i+1:])


def size_selector(backbone, shared_head, detail_head, *, neighbors=False, batch_context=False, batch_size=32):
    """Use the crop encoder for proposals smaller than 32 squared on the 304 scoring raster."""
    if not shared_head.get('shared') or detail_head.get('shared'):
        raise ValueError('Expected a shared classifier and a separate crop classifier')
    if shared_head.get('negative_source') != detail_head.get('negative_source'):
        raise ValueError('Both heads must have the same negative-recording exclusion')
    detail = crop_selector(backbone, detail_head, batch_context=batch_context, batch_size=batch_size)
    shared = crop_selector(backbone, shared_head)
    def select(image, proposals):
        masks = list(proposals)
        small, large = [], []
        for mask in masks:
            area = np.count_nonzero(mask)
            if area:
                group = small if area * 304**2 < 32**2 * mask.size else large
                group.append(mask)
        selected_small = detail(image, small)
        accepted = {id(mask) for mask in selected_small + shared(image, large)}
        if neighbors:
            remaining = [mask for mask in large if id(mask) not in accepted]
            extra = neighbors_of_small(selected_small, remaining)
            accepted.update(id(mask) for mask in detail(image, extra))
        return [mask for mask in masks if id(mask) in accepted]
    return select


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sam', 'backbone', 'head'):
        parser.add_argument(name, type=Path)
    parser.set_defaults(context=False, shared=False)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('fit').add_argument('photos', type=Path)
    sub.add_parser('fit-packages').add_argument('archive', type=Path)
    mixed = sub.add_parser('fit-mixed', help='Fit the same classifier on both training sets')
    mixed.add_argument('--nonlinear', action='store_true', help='Add fixed Fourier features to the mask classifier')
    mixed.add_argument('--shared', action='store_true', help='Pool all masks from one full-frame feature encoder pass')
    mixed.add_argument('--context', action='store_true', help='Include an unmasked crop with 25% padding per side')
    mixed.add_argument('--mine', nargs=3, metavar=('TEACHER', 'CONTROL_REPLAY', 'SOURCE'),
                       help='Add false positives from one parcel-free training recording')
    mixed.add_argument('photos', type=Path)
    mixed.add_argument('archive', type=Path)
    check = sub.add_parser('check')
    check.add_argument('video', type=Path)
    check.add_argument('controls', type=Path)
    check.add_argument('--review', type=Path, help='Save annotated and predicted moving-carton masks side by side')
    packages = sub.add_parser('packages')
    packages.add_argument('replay', type=Path)
    packages.add_argument('--originals', type=Path, help='Detect and classify on original Package-Seg JPEGs')
    variants = packages.add_mutually_exclusive_group()
    variants.add_argument('--original-crops', action='store_true', help='Classify from original pixels using 304-raster proposals')
    variants.add_argument('--tiles', action='store_true', help='Add nonduplicate contours from four overlapping views')
    sorting = sub.add_parser('sorting')
    sorting.add_argument('replay', type=Path)
    sorting.add_argument('--review-video', type=Path, help='Render every annotated sample with its matched contours')
    for check_mode in (check, packages, sorting):
        check_mode.add_argument('--reject-surfaces', action='store_true', help='Reject broad masks surrounding multiple separate detections')
        check_mode.add_argument('--batch-size', type=int, default=32, help='Maximum crop batch size')
        check_mode.add_argument('--batch-context', action='store_true', help='Encode masked and surrounding crops in the same batch')
        check_mode.add_argument('--neighbors', action='store_true', help='Recheck touching medium masks with crop features')
        check_mode.add_argument('--small-head', type=Path, help='Use separate crop features for small mask proposals')
    args = parser.parse_args()
    torch.set_num_threads(3)
    backbone = YOLO(args.backbone).model.cpu().eval()
    if args.command in ('fit', 'fit-packages', 'fit-mixed'):
        fit(args, backbone)
        return
    head = torch.load(args.head, map_location='cpu', weights_only=True)
    if args.batch_size < 1:
        parser.error('--batch-size must be positive')
    if args.neighbors and not args.small_head:
        parser.error('--neighbors requires --small-head')
    if args.small_head:
        detail = torch.load(args.small_head, map_location='cpu', weights_only=True)
        select = size_selector(backbone, head, detail, neighbors=args.neighbors,
                               batch_context=args.batch_context, batch_size=args.batch_size)
    else:
        select = crop_selector(backbone, head, batch_context=args.batch_context, batch_size=args.batch_size)
    if args.reject_surfaces:
        classify = select
        def select(image, proposals):
            detected = classify(image, proposals)
            return [mask for mask in detected if not surrounding_surface(mask, detected)]
    if args.command in ('packages', 'sorting'):
        archive = getattr(args, 'originals', None)
        tiles = getattr(args, 'tiles', False)
        original_crops = getattr(args, 'original_crops', False)
        if (tiles or original_crops) and not archive:
            parser.error('This variant requires --originals')
        video = getattr(args, 'review_video', None)
        with (ZipFile(archive) if archive else nullcontext()) as originals, (TemporaryDirectory() if video else nullcontext()) as review_dir:
            report = score_replay(args.replay, args.sam, select, sorting=args.command == 'sorting', originals=originals,
                                  tiles=tiles, original_crops=original_crops, review_dir=review_dir)
            if video:
                subprocess.run(['ffmpeg', '-v', 'error', '-n', '-framerate', '1', '-i', str(Path(review_dir) / '%04d.png'),
                                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(video)], check=True)
        print(json.dumps(report, indent=2))
        return
    print(json.dumps(dict(cartons=audit(args.video, args.sam, 'fastsam', crop_filter=select, review=args.review),
                          controls=evaluate(args.controls, args.sam, crop_filter=select, exclude=head.get('negative_source')),
                          training={k: head[k] for k in ('images', 'positives', 'negatives', 'negative_source', 'mined_count') if k in head},
                          weights={k: hashlib.sha256(getattr(args,k).read_bytes()).hexdigest()
                                   for k in ('sam', 'backbone', 'head', 'small_head') if getattr(args, k)}), indent=2))


if __name__ == '__main__':
    main()
