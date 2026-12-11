"""Score frame-wide motion proposals on the annotated SLAM and empty conveyor clips."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np

from slam_localization import REFERENCE, iou

SLAM = '994fa9464a9269aa1180f4cb03d37ad91784c239a2238a6388fc1b763bf39725'
CONTROL = '8e5aaaa96b5bab2abf6de7a5da40412f8dcfb3432afca58d87eab21763ece8e9'


def evaluate(source, verify=False):
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest not in (SLAM, CONTROL):
        raise ValueError('Expected a pinned conveyor recording')
    width, height = 360, 202
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', source, '-t', '10',
                                   '-map', '0:v:0', '-vf', 'fps=25,scale=360:202',
                                   '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'])
    frames = np.frombuffer(raw, np.uint8).reshape(-1, height, width, 3)
    if len(frames) != (250 if digest == SLAM else 193):
        raise ValueError('Incomplete evaluation sequence')
    model = cv2.createBackgroundSubtractorMOG2(history=125, varThreshold=16, detectShadows=True)
    found, nonempty, proposals = {}, 0, 0
    samples = []
    sample_indices = set(REFERENCE) if digest == SLAM else set(range(18, 192, 25))
    for i, frame in enumerate(frames):
        foreground = model.apply(frame)
        if i == 0:
            continue  # First observation initializes the background.
        mask = np.uint8(foreground == 255)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
        _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
        boxes = [(x,y,w,h) for x,y,w,h,area in stats[1:] if area >= 40 and w >= 5 and h >= 4]
        proposals += len(boxes)
        nonempty += bool(boxes)
        if verify and i in sample_indices:
            samples.append(dict(frame=i, boxes=np.asarray(boxes).tolist()))
        if digest == SLAM and i in REFERENCE:
            found[i] = round(max((iou(REFERENCE[i], box) for box in boxes), default=0), 3)
    if digest == SLAM and set(found) != set(REFERENCE):
        raise ValueError('Missing annotated frame')
    verified = None
    if verify:
        script = Path(__file__).with_name('verify_motion_crops.cjs')
        result = subprocess.check_output(['node', script, source], input=json.dumps(samples).encode())
        kept = json.loads(result)
        verified = dict(sample_frames=len(kept), tested=sum(len(row['boxes']) for row in samples),
                        retained=sum(len(row['boxes']) for row in kept),
                        nonempty=sum(bool(row['boxes']) for row in kept))
        if digest == SLAM:
            verified['boxIoU'] = {row['frame']: round(max((iou(REFERENCE[row['frame']], box)
                                  for box in row['boxes']), default=0), 3) for row in kept}
    return dict(verified=verified, frames=len(frames), nonempty=nonempty, proposals=proposals, boxIoU=found)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--verify', action='store_true', help='Test the trained carton crop verifier on fixed frames')
    print(json.dumps(evaluate(**vars(parser.parse_args()))))
