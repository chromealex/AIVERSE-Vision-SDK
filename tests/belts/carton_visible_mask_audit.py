"""Measure full-frame mask proposal coverage on the annotated moving conveyor clip."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment
from ultralytics import FastSAM, YOLO


def visible_masks(frame, width, height):
    for polygon in frame['cartons']:
        mask = np.zeros((height, width), np.uint8)
        cv2.fillPoly(mask, [np.asarray(polygon, np.int32).reshape(-1, 2)], 1)
        for blocker in frame['occluders']:
            cv2.fillPoly(mask, [np.asarray(blocker, np.int32).reshape(-1, 2)], 0)
        yield mask.astype(bool)


def compare(proposals, truth, *, by_area=False, touching=False, assignments=False):
    overlaps = np.zeros((len(truth), len(proposals)))
    for i, reference in enumerate(truth):
        for j, candidate in enumerate(proposals):
            overlaps[i, j] = (reference & candidate).sum() / (reference | candidate).sum()
    # Maximize the number of distinct matches first, then their combined IoU.
    score = (len(truth) + 1) * (overlaps >= .5) + overlaps
    rows, cols = linear_sum_assignment(score, maximize=True)
    hits = rows[overlaps[rows, cols] >= .5]
    report = dict(matched=len(hits), cartons=len(truth),
                proposals=len(proposals), best_iou=overlaps.max(axis=1, initial=0).round(3).tolist())
    if assignments:
        report['pairs'] = [(int(i), int(j)) for i, j in zip(rows, cols) if overlaps[i, j] >= .5]
    if touching:
        matched = set(hits)
        pairs = both = 0
        kernel = np.ones((3, 3), np.uint8)
        for i, mask in enumerate(truth):
            neighborhood = cv2.dilate(mask.astype(np.uint8), kernel).astype(bool)
            for j in range(i):
                if np.any(neighborhood & truth[j]):
                    pairs += 1
                    both += int(i in matched and j in matched)
        report.update(touching_pairs=pairs, both_matched=both)
    if by_area:
        areas = np.array([np.count_nonzero(ref) for ref in truth])
        report['area'] = {}
        for label, small, large in [('under_32_squared', 0, 32**2), ('32_to_64_squared', 32**2, 64**2),
                                    ('64_squared_and_up', 64**2, np.inf)]:
            group = (areas >= small) & (areas < large)
            report['area'][label] = dict(references=int(group.sum()), matched=int(group[hits].sum()))
    return report


def verified_masks(image, masks, verify):
    # The verifier learned pixel dimensions on the 304 x 304 training raster.
    rgb = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), (304, 304))
    candidates, vectors = [], []
    for mask in masks:
        scaled = cv2.resize(mask.astype(np.uint8), (304, 304), interpolation=cv2.INTER_NEAREST)
        if scaled.any():
            candidates.append(mask)
            vectors.append(verify.features(rgb, scaled))
    if not vectors:
        return []
    return [mask for mask, p in zip(candidates, verify(vectors), strict=True) if p >= .5]


def moving_masks(previous, image, masks):
    from moving_carton_masks import textured_displacement

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    prior = cv2.cvtColor(previous, cv2.COLOR_BGR2GRAY)
    flow = cv2.calcOpticalFlowFarneback(gray, prior, None, .5, 3, 15, 3, 5, 1.2, 0)
    flow -= np.median(flow.reshape(-1, 2), axis=0)
    textured = cv2.cornerMinEigenVal(gray, 3) > .0001
    return [mask for mask in masks if textured_displacement(flow, mask, textured)]


def supported_masks(image, masks, detector):
    """Keep distinct segment boundaries corroborated by the full-frame parcel model."""
    result, = detector.predict(image, imgsz=480, conf=.08, iou=.5, retina_masks=True,
                               device='cpu', verbose=False)
    if result.masks is None or not len(masks):
        return []
    support = result.masks.data.cpu().numpy() > .5
    pairs = []
    for i, mask in enumerate(masks):
        for j, other in enumerate(support):
            overlap = np.count_nonzero(mask & other) / max(1, np.count_nonzero(mask | other))
            if overlap >= .5:
                pairs.append((overlap, i, j))
    selected, used = set(), set()
    for _, i, j in sorted(pairs, reverse=True):
        if i not in selected and j not in used:
            selected.add(i)
            used.add(j)
    return [masks[i] for i in sorted(selected)]


def review_panel(image, masks, caption):
    panel = cv2.copyMakeBorder(image, 30, 0, 0, 0, cv2.BORDER_CONSTANT, value=(38, 29, 22))
    cv2.putText(panel, caption, (10, 21), cv2.FONT_HERSHEY_SIMPLEX, .49, (242, 242, 242), 1, cv2.LINE_AA)
    for index, mask in enumerate(masks):
        color = [(255, 197, 98), (83, 211, 255), (170, 239, 96), (203, 140, 255)][index % 4]
        contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(panel[30:], contours, -1, color, 2, cv2.LINE_AA)
    return panel


def audit(source, weights, mode, verifier=None, motion=False, support=None, crop_filter=None, review=None):
    root = Path(__file__).parent
    annotation = json.loads((root / 'cartons-visible-outlines.json').read_text())
    expected = json.loads((root / 'parcel-passes.json').read_text())[annotation['source']]['sha256']
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError('Video does not match the annotated recording')
    width, height = annotation['raster']
    labels = annotation['frames']
    sys.path.insert(0, str(root.parent / 'native'))
    filters = rf'fps=50,scale={width}:{height},select=eq(mod(n\,50)\,24)'
    samples_per_frame = 1
    if motion:
        filters += r'+eq(mod(n\,50)\,20)'
        samples_per_frame = 2
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(source), '-vf', filters,
                                    '-frames:v', str(len(labels) * samples_per_frame), '-pix_fmt', 'bgr24', '-fps_mode',
                                    'passthrough', '-f', 'rawvideo', '-'])
    images = np.frombuffer(data, np.uint8).reshape(len(labels), samples_per_frame, height, width, 3)
    model = (FastSAM if mode == 'fastsam' else YOLO)(weights)
    options = dict(imgsz=640, conf=.4, iou=.9) if mode == 'fastsam' else dict(imgsz=480, conf=.02, iou=.95)
    detector = YOLO(support) if support else None
    verify = None
    if verifier:
        from parcel_shape_verifier import scorer
        verify = scorer(verifier)
    report, panels = [], []
    for samples, frame in zip(images, labels, strict=True):
        image = samples[-1]
        result, = model.predict(image, retina_masks=True, device='cpu', verbose=False, **options)
        masks = [] if result.masks is None else result.masks.data.cpu().numpy() > .5
        if crop_filter is not None:
            masks = crop_filter(image, masks)
        if detector is not None:
            masks = supported_masks(image, masks, detector)
        if motion:
            masks = moving_masks(samples[0], image, masks)
        if verify:
            masks = verified_masks(image, masks, verify)
        refs = list(visible_masks(frame, width, height))
        row = compare(masks, refs)
        if review:
            source_frame = 24 + 50 * len(report)
            left = review_panel(image, refs, f"Frame {source_frame}   |   Reference: {len(refs)}")
            right = review_panel(image, masks, f"Predicted: {len(masks)}   |   Matched: {row['matched']}/{len(refs)}")
            panels.append(cv2.hconcat((left, right)))
        report.append(row)
    if review and not cv2.imwrite(str(review), cv2.vconcat(panels)):
        raise OSError(f'Could not write review image: {review}')
    if support:
        options.update(support_sha256=hashlib.sha256(support.read_bytes()).hexdigest(),
                       support_conf=.08, support_image_size=480, support_nms=.5, support_mask_iou=.5)
    if motion:
        options.update(motion=True)
    if verifier:
        options.update(verifier_sha256=hashlib.sha256(verifier.read_bytes()).hexdigest(), verifier_threshold=.5)
    return dict(mode=mode, weights_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),
                options=options, totals={k: sum(row[k] for row in report)
                                         for k in ('matched', 'cartons', 'proposals')}, frames=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('--mode', required=True, choices=('fastsam', 'parcel'))
    parser.add_argument('--verifier', type=Path, help='Pretrained parcel shape classifier')
    parser.add_argument('--motion', action='store_true', help='Require coherent motion on textured pixels')
    parser.add_argument('--support', type=Path, help='Require independent parcel segmentation evidence')
    args = parser.parse_args()
    print(json.dumps(audit(args.source, args.weights, args.mode, args.verifier, args.motion, args.support), indent=2))
