"""Score full-frame motion and motion-supported FastSAM carton proposals."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
from ultralytics import FastSAM

from conveyor_motion_audit import CONTROL
from slam_localization import iou
from parcel_shape_verifier import features, scorer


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


def segment(model, frame):
    result, = model.predict(frame, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
    if result.masks is not None:
        for mask in result.masks.data.cpu().numpy():
            visible = mask > .5
            if visible.shape != frame.shape[:2]:
                raise ValueError('Unregistered segmentation mask')
            if visible.sum() >= 40:
                yield visible, cv2.boundingRect(visible.astype(np.uint8))


def proposals(model, frame, moving, classify=None):
    _, _, stats, _ = cv2.connectedComponentsWithStats(moving.astype(np.uint8))
    motion = [row[:4].tolist() for row in stats[1:] if row[4] >= 40 and row[2] >= 5 and row[3] >= 4]
    all_masks, supported, vectors = [], [], []
    for visible, box in segment(model, frame):
        all_masks.append(box)
        if classify:
            vectors.append(features(frame[..., ::-1], visible.astype(np.uint8)))
        if np.count_nonzero(moving & visible) >= .5*visible.sum():
            supported.append(box)
    choices = dict(motion=motion, segmentation=all_masks, combined=supported)
    if classify:
        probabilities = classify(vectors) if vectors else []
        choices['trained'] = [box for box, p in zip(all_masks, probabilities, strict=True) if p >= .5]
    return choices


def evaluate(source, model, classify=None):
    belts = Path(__file__).resolve().parents[1] / 'belts'
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest == json.loads((belts/'parcel-passes.json').read_text())['cartons.mp4']['sha256']:
        truth = json.loads((belts/'cartons-reference.json').read_text())
    elif digest == CONTROL:
        truth = [[] for _ in range(8)]
    else:
        raise ValueError('Unknown recording')
    mog = cv2.createBackgroundSubtractorMOG2(history=250, varThreshold=16, detectShadows=True)
    totals = {name:[0,0] for name in ('motion','segmentation','combined')}
    if classify:
        totals['trained'] = [0,0]
    samples = []
    command = ['ffmpeg','-nostdin','-v','error','-i',source,'-map','0:v:0','-vf','fps=50,scale=360:202',
               '-frames:v','375','-pix_fmt','bgr24','-f','rawvideo','-']
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        try:
            for index in range(375):
                data = proc.stdout.read(360*202*3)
                frame = np.frombuffer(data, np.uint8).reshape(202,360,3)
                foreground = mog.apply(frame)
                if index % 50 != 24:
                    continue
                moving = cv2.morphologyEx(np.uint8(foreground == 255), cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
                masks = proposals(model, frame, moving.astype(bool), classify)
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
    args = parser.parse_args()
    if hashlib.sha256(args.weights.read_bytes()).hexdigest() != 'c9f78716a81c7aff0d608ccc73e1b82ab3aaad86005049f6a92106a0be6d0844':
        raise ValueError('Unexpected FastSAM-s weights')
    sam = FastSAM(str(args.weights))
    classify = scorer(args.classifier) if args.classifier else None
    for video in args.videos:
        print(json.dumps({video.name:evaluate(video,sam,classify)}), flush=True)
