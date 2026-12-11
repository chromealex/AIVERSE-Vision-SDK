"""Measure full-frame anonymous joint detection on two fixed CAVIAR shop views."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import cv2
from ultralytics import YOLO
from tile_review import candidate_tiles, same, nested
from mall_review import CLIPS, SHA, ENTRANCE, ENTRANCE_SHA, measure, references, samples

DIGESTS = {
    '869e83fcdffdc7371fa4e34cd8e51c838cc729571d1635e5141e3075e9319dc0',
    '29b17eaf3a3117cbea906090dbedf9159f7c6a49db58ec8b99ed2dfde1cf6eb2',
}


def body_joints(joints):
    return {index: (x, y) for index, (x, y, confidence) in enumerate(joints)
            if index >= 5 and confidence >= .5}


def visible_poses(result):
    poses = [body_joints(joints) for joints in result.keypoints.data.tolist()]
    return [pose for pose in poses if len(pose) >= 4]


def box_iou(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - intersection
    return intersection / max(1, union)


def confirmed_poses(image, result, verifier, size, device):
    boxes = result.boxes.xyxy.tolist()
    poses = [body_joints(joints) for joints in result.keypoints.data.tolist()]
    scores = result.boxes.conf.tolist()
    strong = [i for i, score in enumerate(scores) if score >= .25 and len(poses[i]) >= 4]
    weak = [i for i, score in enumerate(scores) if score < .25 and len(poses[i]) >= 8
            and {5, 6, 11, 12}.issubset(poses[i])]
    if not weak:
        return [poses[i] for i in strong]
    person_id, = (i for i, label in verifier.names.items() if label == "person")
    people, = verifier.predict(image, imgsz=size, classes=[person_id], conf=.4, device=device, verbose=False)
    confirmed = list(strong)
    if people.masks is None:
        return [poses[i] for i in strong]
    masks = people.masks.xy
    for box, polygon in zip(people.boxes.xyxy.tolist(), masks, strict=True):
        if len(polygon) < 3:
            continue
        overlaps = [box_iou(candidate, box) for candidate in boxes]
        if any(overlaps[i] >= .5 for i in confirmed):
            continue
        candidates = [i for i in weak if overlaps[i] >= .5 and
                      all(cv2.pointPolygonTest(polygon, poses[i][j], False) >= 0 for j in (5,6,11,12))]
        if candidates:
            confirmed.append(max(candidates, key=overlaps.__getitem__))
    return [poses[i] for i in confirmed]


def load_verifier(path):
    if path is None:
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != '55ed65c56c91713d23e8402371c6c49a6fd84f257f7dce452e8d70e41dcbe152':
        raise ValueError('Expected YOLO11n-seg verifier')
    return YOLO(path)


def tile_supplement(model, image, poses, device):
    side = round(min(image.size) * 2/3)
    tiles = list(candidate_tiles(image, side))
    candidates = []
    results = model.predict([crop for _, _, crop in tiles], imgsz=960, conf=.5,
                            device=device, verbose=False)
    for (x, y, _), result in zip(tiles, results, strict=True):
        for pose in visible_poses(result):
            if len(pose) < 6:
                continue
            xs, ys = zip(*pose.values())
            if ((x and min(xs) < 4) or (y and min(ys) < 4)
                    or (x + side < image.width and max(xs) >= side-4)
                    or (y + side < image.height and max(ys) >= side-4)):
                continue
            candidates.append({j: (px+x, py+y) for j, (px, py) in pose.items()})
    merged = list(poses)
    for pose in sorted(candidates, key=len, reverse=True):
        if not any(same(pose, other) or nested(pose, other) for other in merged):
            merged.append(pose)
    return merged


def audit(weights, folder, output, size, tiles=False, device='cpu', verifier_weights=None, storefront=False):
    if hashlib.sha256(weights.read_bytes()).hexdigest() not in DIGESTS:
        raise ValueError('Expected YOLO11n-pose or YOLO11m-pose weights')
    model = YOLO(weights)
    verifier = load_verifier(verifier_weights)
    report = {}
    clips, hashes = ([CLIPS[2]], SHA) if storefront else (ENTRANCE, ENTRANCE_SHA)
    for name, xml, length in clips:
        video, labels = folder / (name + '.mpg'), folder / (xml + '.xml')
        for path in (video, labels):
            if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[path.name]:
                raise ValueError(f'Unexpected asset {path.name}')
        refs = references(labels, name, length)
        frames, times = [], []
        for index, image in samples(video, length, refs):
            if index not in refs:
                continue
            start = perf_counter()
            result, = model.predict(image, imgsz=size, conf=.05 if verifier else .25, device=device, verbose=False)
            poses = confirmed_poses(image, result, verifier, size, device) if verifier else visible_poses(result)
            if tiles:
                poses = tile_supplement(model, image, poses, device)
            times.append(perf_counter() - start)
            frames.append(dict(frame=index, **measure(refs[index], poses, half_pixel=True)))
        if [row['frame'] for row in frames] != list(refs):
            raise ValueError('Missing reference frames')
        totals = {key: sum(row[key] for row in frames) for key in frames[0] if key != 'frame'}
        report[name] = dict(weights=weights.name, size=size, tiles=tiles, verified=bool(verifier), device=device, totals=totals, frames=frames, medianInferenceMs=1000*median(times))
        print(name, totals, report[name]['medianInferenceMs'], flush=True)
    output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights', 'folder', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--size', type=int, default=640, choices=(640, 1280))
    parser.add_argument('--tiles', action='store_true')
    parser.add_argument('--device', choices=('cpu', 'mps'), default='cpu')
    parser.add_argument('--verifier-weights', type=Path)
    parser.add_argument('--storefront', action='store_true', help='Audit the full ThreePastShop2front recording')
    audit(**vars(parser.parse_args()))
