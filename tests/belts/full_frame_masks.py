"""Experimental full-frame parcel interiors learned from Package-Seg training polygons."""
import argparse
import json
from pathlib import Path
import zipfile

import cv2
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from joblib import dump

SIDE = 304


def features(rgb):
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    channels = [lab]
    for sigma in (2, 6, 16):
        mean = cv2.GaussianBlur(lab, (0, 0), sigma)
        channels.extend([mean, lab - mean])
    gray = lab[:, :, 0]
    dx = cv2.Sobel(gray, cv2.CV_32F, 1, 0)
    dy = cv2.Sobel(gray, cv2.CV_32F, 0, 1)
    gradient = cv2.magnitude(dx, dy)
    for sigma in (1, 4):
        channels.append(cv2.GaussianBlur(gradient, (0, 0), sigma)[:, :, None])
    return np.concatenate(channels, axis=2).reshape(SIDE * SIDE, -1)


def train(archive, *, balanced=True):
    rng = np.random.default_rng(42)
    samples, targets = [], []
    with zipfile.ZipFile(archive) as z:
        names = sorted(n for n in z.namelist() if n.startswith('images/train/') and n.endswith('.jpg'))
        for name in names:
            rgb = cv2.imdecode(np.frombuffer(z.read(name), np.uint8), cv2.IMREAD_COLOR)
            rgb = cv2.cvtColor(cv2.resize(rgb, (SIDE, SIDE)), cv2.COLOR_BGR2RGB)
            target = np.zeros((SIDE, SIDE), np.uint8)
            label = name.replace('images/', 'labels/')[:-4] + '.txt'
            boundaries = []
            for line in z.read(label).splitlines():
                polygon = np.asarray(line.split()[1:], np.float32).reshape(-1, 2)
                boundaries.append(np.rint(polygon * SIDE).astype(np.int32))
            for contour in boundaries:
                cv2.fillPoly(target, [contour], 1)
            cv2.polylines(target, boundaries, True, 0, 3)
            indices = rng.choice(SIDE * SIDE, size=384, replace=False)
            samples.append(features(rgb)[indices])
            targets.append(target.ravel()[indices])
    model = ExtraTreesClassifier(n_estimators=20, max_depth=14, min_samples_leaf=6,
                                 class_weight="balanced" if balanced else None, random_state=42, n_jobs=4)
    return model.fit(np.concatenate(samples), np.concatenate(targets))


def predict(model, rgb):
    interior = model.predict_proba(features(rgb))[:, 1].reshape(SIDE, SIDE) >= 0.55
    _, owners, stats, _ = cv2.connectedComponentsWithStats(interior.astype(np.uint8))
    runs = []
    for label, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if area < 24:
            continue
        encoded = []
        for j, row in enumerate(owners[y:y+h, x:x+w] == label, int(y)):
            edges = np.flatnonzero(np.diff(np.r_[False, row, False]))
            for start, end in edges.reshape(-1, 2):
                encoded.extend([int(j * SIDE + x + start), int(end - start)])
        runs.append(encoded)
    return runs


def predict_frames(model, folder, output):
    names = json.loads((folder / 'names.json').read_text())
    images = np.memmap(folder / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), SIDE, SIDE, 3)
    with output.open('w') as stream:
        for name, image in zip(names, images, strict=True):
            stream.write(json.dumps(dict(image=name, runs=predict(model, image))) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('archive', 'decoded_test', 'output'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--extra', type=Path, help='Additional decoded 304px dataset for independent evaluation')
    parser.add_argument('--unweighted', action='store_true', help='Use the original foreground/background pixel frequencies')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    model = train(args.archive, balanced=not args.unweighted)
    dump(model, args.output / 'interiors.joblib', compress=3)
    names = json.loads((args.decoded_test / 'names.json').read_text())
    if len(names) != 292 or not all(n.startswith('images/test/') for n in names):
        raise ValueError('Expected the Package-Seg test split')
    predict_frames(model, args.decoded_test, args.output / 'masks.jsonl')
    if args.extra:
        predict_frames(model, args.extra, args.output / 'extra-masks.jsonl')
