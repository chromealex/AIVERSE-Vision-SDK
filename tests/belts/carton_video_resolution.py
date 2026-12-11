"""Compare identical low-resolution parcel proposals classified at three video resolutions."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
from time import perf_counter

import cv2
import numpy as np
import torch
from ultralytics import FastSAM, YOLO

from carton_masked_crops import crop_selector
from carton_visible_mask_audit import compare, visible_masks


def decode(video, size, count):
    width, height = size
    filters = rf'fps=50,scale={width}:{height},select=eq(mod(n\,50)\,24)'
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(video), '-vf', filters,
                                    '-frames:v', str(count), '-pix_fmt', 'bgr24', '-fps_mode', 'passthrough',
                                    '-f', 'rawvideo', '-'])
    return np.frombuffer(data, np.uint8).reshape(count, height, width, 3)


def run(args):
    root = Path(__file__).parent
    annotation = json.loads((root / 'cartons-visible-outlines.json').read_text())
    digest = hashlib.sha256(args.video.read_bytes()).hexdigest()
    if digest != json.loads((root / 'parcel-passes.json').read_text())[annotation['source']]['sha256']:
        raise ValueError('Video and manual annotations differ')
    width, height = annotation['raster']
    labels = [list(visible_masks(frame, width, height)) for frame in annotation['frames']]
    sizes = [(width, height), (640, 360), (1920, 1080)]
    frames = [decode(args.video, size, len(labels)) for size in sizes]
    torch.set_num_threads(3)
    cv2.setNumThreads(1)
    model = FastSAM(args.sam)
    select = crop_selector(YOLO(args.backbone).model.cpu().eval(),
                           torch.load(args.head, map_location='cpu', weights_only=True))

    def predict(i, variant):
        result, = model.predict(frames[0][i], imgsz=640, conf=.4, iou=.9, retina_masks=True,
                                device='cpu', verbose=False)
        masks = [] if result.masks is None else list(result.masks.data.cpu().numpy() > .5)
        image = frames[variant][i]
        return select(image, masks)

    for variant in range(len(sizes)):
        predict(0, variant)
    timings = [[] for _ in sizes]
    rows = [[] for _ in sizes]
    for repeat in range(3):
        for i, refs in enumerate(labels):
            for offset in range(len(sizes)):
                variant = (offset + repeat + i) % len(sizes)
                start = perf_counter()
                selected = predict(i, variant)
                timings[variant].append(perf_counter()-start)
                row = compare(selected, refs)
                if repeat == 0:
                    rows[variant].append(row)
                elif rows[variant][i] != row:
                    raise RuntimeError('Inconsistent repeat on the same input')

    report = {}
    for size, data, times in zip(sizes, rows, timings, strict=True):
        report[str(size)] = dict(matched=sum(r['matched'] for r in data), references=sum(r['cartons'] for r in data),
                                 false_masks=sum(r['proposals']-r['matched'] for r in data),
                                 mean_ms=round(1000*np.mean(times), 2), p95_ms=round(1000*np.percentile(times,95), 2),
                                 frames_per_second=round(len(times)/sum(times), 2), frames=data)
    return dict(video_sha256=digest, model_sha256={k: hashlib.sha256(getattr(args,k).read_bytes()).hexdigest()
                                                  for k in ('sam','backbone','head')},
                platform=platform.platform(), torch=torch.__version__, torch_threads=torch.get_num_threads(),
                timing='Warmed CPU inference including mask transfer and classification; excludes decode, scoring and rendering.',
                repeats=3, results=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sam', 'backbone', 'head', 'video'):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(parser.parse_args()), indent=2))
