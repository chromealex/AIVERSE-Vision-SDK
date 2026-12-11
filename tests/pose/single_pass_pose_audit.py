"""Measure full-frame anonymous joint detection on two fixed CAVIAR shop views."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from ultralytics import YOLO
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


def audit(weights, folder, output, size):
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
            result, = model.predict(image, imgsz=size, conf=.25, device='cpu', verbose=False)
            poses = visible_poses(result)
            times.append(perf_counter() - start)
            frames.append(dict(frame=index, **measure(refs[index], poses, half_pixel=True)))
        if [row['frame'] for row in frames] != list(refs):
            raise ValueError('Missing reference frames')
        totals = {key: sum(row[key] for row in frames) for key in frames[0] if key != 'frame'}
        report[name] = dict(weights=weights.name, size=size, totals=totals, frames=frames, medianInferenceMs=1000*median(times))
        print(name, totals, report[name]['medianInferenceMs'], flush=True)
    output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights', 'folder', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--size', type=int, default=640, choices=(640, 1280))
    audit(**vars(parser.parse_args()))
