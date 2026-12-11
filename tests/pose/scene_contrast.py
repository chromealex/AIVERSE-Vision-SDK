"""Measure full-frame pose coverage on supplemental shop, dock and empty controls."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from caviar_single_pass import YOLO, candidates
from census import aggregate, classify, still
from group_contrast import enhance_contrast

HERE = Path(__file__).resolve().parent


def samples(root, overlap_path=None):
    wide = json.loads((HERE / 'wide-review.json').read_text())
    census = json.loads((HERE / 'census.json').read_text())
    overlap = json.loads(overlap_path.read_text()) if overlap_path else {}
    if overlap and hashlib.sha256((root / 'Runtime/shop.mp4').read_bytes()).hexdigest() != overlap['sha256']:
        raise ValueError('Overlap labels belong to another shop clip')
    for row in [*wide, *(r for r in census if r['clip'] == 'shop')]:
        additions = overlap.get('additionalPeople', {}).get(str(row.get('frame')), []) if row['clip'] == 'shop' else []
        yield row['clip'], still(root, row), row['people'], row['uncertain'], additions
    video = cv2.VideoCapture(str(root / 'Runtime/empty.mp4'))
    try:
        for _ in range(18):
            ok, frame = video.read()
            if not ok:
                raise ValueError('Missing empty control frame')
            yield 'empty', Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), [], [], []
        if video.read()[0]:
            raise ValueError('Unexpected extra control frame')
    finally:
        video.release()


def compare(root, weights, overlap_path=None):
    sources = json.loads((HERE / 'five-scene-regression/results.json').read_text())['sources']
    for key in ('shop', 'empty', 'dock-1', 'dock-2'):
        entry = sources[key]
        path, digest = ((root / 'Runtime' / (key + '.mp4'), entry['inputSHA256'])
                        if key in ('shop', 'empty') else (root / entry['source'], entry['sourceSHA256']))
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected supplemental input for {key}')
    model = YOLO(str(weights.resolve(strict=True)))
    if model.task != 'pose':
        raise ValueError('Expected COCO pose weights')
    equalize = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    reports = defaultdict(lambda: defaultdict(list))
    for clip, frame, people, uncertain, additions in samples(root, overlap_path):
        for name, image in [('original', frame), ('contrast', enhance_contrast(frame, equalize))]:
            bgr = np.asarray(image)[:, :, ::-1].copy()
            result, = model.predict(bgr, imgsz=1280, conf=.30, device='cpu', verbose=False)
            proposals = list(candidates(result, image))
            centres = [{0: ((l+r)/2, (t+b)/2)} for (l,t,r,b), _ in proposals]
            poses = [pose for _, pose in proposals if pose]
            metrics = classify(people, uncertain, poses)
            metrics.update(frames=1, proposed=len(proposals),
                           matchedBoxCentres=classify(people, uncertain, centres)['matched'])
            reports[clip][name].append(metrics)
            if overlap_path and clip == 'shop':
                reviewed = classify(people + additions, uncertain, poses)
                reports['shopOverlapReview'][name].append(reviewed)
    return dict(weightsSHA256=hashlib.sha256(weights.read_bytes()).hexdigest(),
                scenes={clip:{mode:aggregate(rows) for mode,rows in modes.items()}
                        for clip,modes in reports.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('--shop-overlap', type=Path, help='Local supplemental shop annotation file')
    args = parser.parse_args()
    print(json.dumps(compare(args.assets, args.weights, args.shop_overlap), indent=2))
