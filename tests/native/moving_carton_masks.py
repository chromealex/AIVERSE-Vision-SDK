"""Score full-frame motion and motion-supported FastSAM carton proposals."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
from ultralytics import FastSAM, YOLO

from conveyor_motion_audit import CONTROL
from slam_localization import iou
from parcel_shape_verifier import scorer


def score(boxes, labels):
    pairs = sorted(((iou(box, label), i, j) for i, box in enumerate(boxes)
                    for j, label in enumerate(labels)), reverse=True)
    found, used = set(), set()
    for quality, i, j in pairs:
        if quality < .5:
            break
        if i not in used and j not in found:
            found.add(j)
            used.add(i)
    return len(found), len(boxes)-len(found)


def local_contrast(bgr):
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=2., tileGridSize=(8, 8)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def segment(model, frame, image_size=640):
    result, = model.predict(frame, imgsz=image_size, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
    if result.masks is not None:
        for mask in result.masks.data.cpu().numpy():
            visible = mask > .5
            if visible.shape != frame.shape[:2]:
                raise ValueError('Unregistered segmentation mask')
            if visible.sum() >= 40:
                yield visible, cv2.boundingRect(visible.astype(np.uint8))


def coherent_displacement(flow, mask):
    """Require a majority of mask pixels to share a measurable translation."""
    vectors = flow[mask]
    center = np.median(vectors, axis=0)
    distance = np.linalg.norm(center)
    if distance < 1.5:
        return False
    residual = np.linalg.norm(vectors - center, axis=1)
    return np.count_nonzero(residual <= max(1., .35 * distance)) >= .6 * len(vectors)


def textured_displacement(flow, mask, textured):
    visible = mask & textured
    if np.count_nonzero(visible) < 12:
        return False
    return coherent_displacement(flow, visible)


def proposals(model, frame, moving, flow, textured, classify=None, specialist=None):
    _, _, stats, _ = cv2.connectedComponentsWithStats(moving.astype(np.uint8))
    motion = [row[:4].tolist() for row in stats[1:] if row[4] >= 40 and row[2] >= 5 and row[3] >= 4]
    all_masks, supported, translated, vectors = [], [], [], []
    moving_edges = []
    support_masks = []
    for visible, box in segment(model, frame):
        all_masks.append(box)
        if specialist is not None:
            support_masks.append(visible)
        if textured_displacement(flow, visible, textured):
            moving_edges.append(box)
        if coherent_displacement(flow, visible):
            translated.append(box)
        if classify:
            vectors.append(classify.features(frame[..., ::-1], visible.astype(np.uint8)))
        if np.count_nonzero(moving & visible) >= .5*visible.sum():
            supported.append(box)
    choices = dict(motion=motion, segmentation=all_masks, combined=supported, coherent=translated, textured=moving_edges)
    if classify:
        probabilities = classify(vectors) if vectors else []
        choices['trained'] = [box for box, p in zip(all_masks, probabilities, strict=True) if p >= .5]
    if specialist is not None:
        candidates, confirmed = [], []
        for mask, box in segment(specialist, frame):
            candidates.append(box)
            if any(np.count_nonzero(mask & other) >= .5 * np.count_nonzero(mask | other)
                   for other in support_masks):
                confirmed.append(box)
        choices.update(parcel=candidates, parcelConfirmed=confirmed)
    return choices


def evaluate(source, model, classify=None, specialist=None, clahe=False):
    belts = Path(__file__).resolve().parents[1] / 'belts'
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest == json.loads((belts/'parcel-passes.json').read_text())['cartons.mp4']['sha256']:
        truth = json.loads((belts/'cartons-reference.json').read_text())
    elif digest == CONTROL:
        truth = [[] for _ in range(8)]
    else:
        raise ValueError('Unknown recording')
    mog = cv2.createBackgroundSubtractorMOG2(history=250, varThreshold=16, detectShadows=True)
    totals = {name:[0,0] for name in ('motion','segmentation','combined','coherent','textured')}
    if classify:
        totals['trained'] = [0,0]
    if specialist is not None:
        totals.update(parcel=[0,0], parcelConfirmed=[0,0])
    samples = []
    command = ['ffmpeg','-nostdin','-v','error','-i',source,'-map','0:v:0','-vf','fps=50,scale=360:202',
               '-frames:v','375','-pix_fmt','bgr24','-f','rawvideo','-']
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        try:
            for index in range(375):
                data = proc.stdout.read(360*202*3)
                frame = np.frombuffer(data, np.uint8).reshape(202,360,3)
                foreground = mog.apply(frame)
                if index % 50 == 20:
                    previous = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                if index % 50 != 24:
                    continue
                moving = cv2.morphologyEx(np.uint8(foreground == 255), cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                # Backward flow is registered to the current segmentation masks.
                flow = cv2.calcOpticalFlowFarneback(gray, previous, None, .5, 3, 15, 3, 5, 1.2, 0)
                flow -= np.median(flow.reshape(-1, 2), axis=0)
                corners = cv2.cornerMinEigenVal(gray, blockSize=3)
                textured = corners >= max(1e-6, .01 * corners.max())
                proposal_frame = local_contrast(frame) if clahe else frame
                masks = proposals(model, proposal_frame, moving.astype(bool), flow, textured, classify, specialist)
                samples.append(dict(frame=index, boxes=masks['segmentation']))
                for name, boxes in masks.items():
                    hits, extras = score(boxes, truth[index//50])
                    totals[name][0] += hits
                    totals[name][1] += extras
            if proc.wait():
                raise RuntimeError('Video decode failed')
        finally:
            if proc.poll() is None:
                proc.kill()
    verifier = Path(__file__).with_name('verify_motion_crops.cjs')
    checked = json.loads(subprocess.check_output(['node',verifier,source,'50'],input=json.dumps(samples).encode()))
    totals['appearance'] = [0,0]
    for sample, labels in zip(checked, truth, strict=True):
        hits, extras = score(sample['boxes'], labels)
        totals['appearance'][0] += hits
        totals['appearance'][1] += extras
    return dict(samples=len(truth), references=sum(map(len,truth)), matches_and_unmatched=totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    parser.add_argument('videos', nargs='+', type=Path)
    parser.add_argument('--classifier', type=Path)
    parser.add_argument('--parcel-weights', type=Path, help='Also score single-category parcel masks supported by FastSAM')
    parser.add_argument('--clahe', action='store_true', help='Apply local luminance equalization before segmentation')
    args = parser.parse_args()
    if hashlib.sha256(args.weights.read_bytes()).hexdigest() != 'c9f78716a81c7aff0d608ccc73e1b82ab3aaad86005049f6a92106a0be6d0844':
        raise ValueError('Unexpected FastSAM-s weights')
    sam = FastSAM(str(args.weights))
    classify = scorer(args.classifier, sam) if args.classifier else None
    specialist = YOLO(str(args.parcel_weights)) if args.parcel_weights else None
    if specialist is not None and (specialist.task != 'segment' or len(specialist.names) != 1):
        raise ValueError('Expected single-category segmentation weights')
    for video in args.videos:
        print(json.dumps({video.name:evaluate(video,sam,classify,specialist,args.clahe)}), flush=True)
