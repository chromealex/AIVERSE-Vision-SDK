"""Measure full-frame anonymous joint detection on two fixed CAVIAR shop views."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from ultralytics import YOLO
from tile_review import candidate_tiles, same, nested
from mall_review import ENTRANCE, ENTRANCE_SHA, measure, references, samples

DIGESTS = {
    '869e83fcdffdc7371fa4e34cd8e51c838cc729571d1635e5141e3075e9319dc0',
    '29b17eaf3a3117cbea906090dbedf9159f7c6a49db58ec8b99ed2dfde1cf6eb2',
}


def visible_poses(result):
    poses = []
    for joints in result.keypoints.data.tolist():
        pose = {index: (x, y) for index, (x, y, confidence) in enumerate(joints)
                if index >= 5 and confidence >= .5}
        if len(pose) >= 4:
            poses.append(pose)
    return poses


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


def audit(weights, folder, output, size, tiles=False, device='cpu'):
    if hashlib.sha256(weights.read_bytes()).hexdigest() not in DIGESTS:
        raise ValueError('Expected YOLO11n-pose or YOLO11m-pose weights')
    model = YOLO(weights)
    report = {}
    for name, xml, length in ENTRANCE:
        video, labels = folder / (name + '.mpg'), folder / (xml + '.xml')
        for path in (video, labels):
            if hashlib.sha256(path.read_bytes()).hexdigest() != ENTRANCE_SHA[path.name]:
                raise ValueError(f'Unexpected asset {path.name}')
        refs = references(labels, name, length)
        frames, times = [], []
        for index, image in samples(video, length, refs):
            if index not in refs:
                continue
            start = perf_counter()
            result, = model.predict(image, imgsz=size, conf=.25, device=device, verbose=False)
            poses = visible_poses(result)
            if tiles:
                poses = tile_supplement(model, image, poses, device)
            times.append(perf_counter() - start)
            frames.append(dict(frame=index, **measure(refs[index], poses, half_pixel=True)))
        if [row['frame'] for row in frames] != list(refs):
            raise ValueError('Missing reference frames')
        totals = {key: sum(row[key] for row in frames) for key in frames[0] if key != 'frame'}
        report[name] = dict(weights=weights.name, size=size, tiles=tiles, device=device, totals=totals, frames=frames, medianInferenceMs=1000*median(times))
        print(name, totals, report[name]['medianInferenceMs'], flush=True)
    output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights', 'folder', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--size', type=int, default=640, choices=(640, 1280))
    parser.add_argument('--tiles', action='store_true')
    parser.add_argument('--device', choices=('cpu', 'mps'), default='cpu')
    audit(**vars(parser.parse_args()))
