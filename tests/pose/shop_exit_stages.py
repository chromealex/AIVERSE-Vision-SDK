"""Audit person box and skeleton coverage at fixed thresholds on a shop recording."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image
import numpy as np
from ultralytics import YOLO

from backend import mirror_agreement, unmirror_pose
from caviar_single_pass import candidates
from caviar_shoulders import ADDITIONAL_CLIP, ADDITIONAL_SHA, summarize, visible_shoulder
from mall_review import ENTRANCE, ENTRANCE_SHA, SHOP_EXIT, SHOP_EXIT_SHA, assign_centres, references, samples
from overlay import links
from retail_pose import JOINTS, crop, joints, session
from tile_review import geom


def crop_poses(result, image, model, partial):
    for box in result.boxes.xyxy.cpu().numpy():
        tensor, transform = crop(image, box)
        xx, yy = model.run(None, {'input': tensor[None]})
        pose = joints(xx[0], yy[0], transform, image.size, partial=partial)
        if partial and (len(pose) < 4 or sum(a in pose and b in pose for a,b in links) < 3):
            pose = {}
        yield box, pose


def score(directory, weights, joint_archive=None, partial=False, shop_entrance=False, shop_wait=False):
    name, annotation, length = ENTRANCE[0] if shop_entrance else SHOP_EXIT
    hashes = ENTRANCE_SHA if shop_entrance else SHOP_EXIT_SHA
    if shop_wait:
        name, annotation, length = ADDITIONAL_CLIP
        hashes = ADDITIONAL_SHA
    for filename in (name+'.mpg', annotation+'.xml'):
        digest = hashes[filename]
        if hashlib.sha256((directory / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected file: {filename}')
    net = YOLO(str(weights.resolve(strict=True)))
    joint_model = session(joint_archive, JOINTS) if joint_archive else None
    if joint_model and net.names.get(0) != 'person':
        raise ValueError('Expected COCO person detector')
    if not joint_model and net.task != 'pose':
        raise ValueError('Expected COCO pose weights')
    def predict(bgr, cutoff):
        result, = net.predict(bgr, imgsz=1280, conf=cutoff, classes=[0], device='cpu', verbose=False)
        return result

    def decode(result, image):
        return crop_poses(result, image, joint_model, partial) if joint_model else candidates(result, image)

    refs = references(directory / (annotation+'.xml'), name, length)
    frames = ElementTree.parse(directory / (annotation+'.xml')).getroot().findall('frame')
    observations = defaultdict(lambda: {'left': [], 'right': []})
    totals = defaultdict(lambda: defaultdict(Counter))
    for index, image in samples(directory / (name+'.mpg'), length, refs):
        if index not in refs:
            continue
        rows = refs[index]
        bgr = np.asarray(image)[:, :, ::-1].copy()
        for cutoff in (.10, .30):
            result = predict(bgr, cutoff)
            raw, supported, skeletons, verified = [], [], [], []
            if cutoff == .10:
                opposite = predict(bgr[:, ::-1].copy(), cutoff)
                flipped = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                reflected = [unmirror_pose(p, image.width) for _, p in decode(opposite, flipped) if p]
            scores = result.boxes.conf.cpu().tolist()
            for confidence, ((l,t,r,b), pose) in zip(scores, decode(result, image), strict=True):
                centre = ((l+r)/2, (t+b)/2)
                raw.append(centre)
                if pose:
                    supported.append(centre)
                    skeletons.append(pose)
                    if cutoff == .10 and (confidence >= .30 or any(mirror_agreement(pose, q) for q in reflected)):
                        verified.append(pose)
            modes = [('boxes', raw), ('supported_boxes', supported), ('poses', [geom(p)[:2] for p in skeletons])]
            if cutoff == .10:
                modes.append(('weak_mirror_check', [geom(p)[:2] for p in verified]))
            for mode, centres in modes:
                count = totals[cutoff][mode]
                paired = assign_centres(rows, centres)
                if mode in ('poses', 'weak_mirror_check'):
                    points = skeletons if mode == 'poses' else verified
                    people = frames[index].findall('objectlist/object')
                    for i, (row, person) in enumerate(zip(rows, people, strict=True)):
                        height = row['box'][3] - row['box'][1]
                        for side, joint in [('left', 5), ('right', 6)]:
                            expected = visible_shoulder(person, side)
                            if expected is not None:
                                actual = points[paired[i]].get(joint) if i in paired else None
                                observations[cutoff, mode][side].append((actual, expected, height))
                for i, row in enumerate(rows):
                    height = row['box'][3] - row['box'][1]
                    band = 'small' if height < 32 else 'larger'
                    count[band+'_references'] += 1
                    count[band+'_matches'] += int(i in paired)
                count['unmatched_occupied' if rows else 'unmatched_empty'] += len(centres)-len(paired)
    for (cutoff, mode), by_side in observations.items():
        totals[cutoff][mode]['shoulders'] = {side: summarize(points) for side, points in by_side.items()}
    return dict(weights_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(), stages=totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('directory','weights'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--joint-archive', type=Path, help='Estimate poses on person boxes using the pinned RTMPose archive')
    parser.add_argument('--partial', action='store_true', help='Accept four joints and three links on RTMPose crops')
    recordings = parser.add_mutually_exclusive_group()
    recordings.add_argument('--shop-wait', action='store_true', help='Score the recording with visible shoulder labels')
    recordings.add_argument('--shop-entrance', action='store_true', help='Repeat on the separate shop entrance recording')
    args = parser.parse_args()
    if args.partial and not args.joint_archive:
        parser.error('--partial requires --joint-archive')
    print(json.dumps(score(**vars(args)), indent=2))
