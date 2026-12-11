"""Measure two crop classifiers on the same sequence of decoded conveyor frames."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import torch
from ultralytics import FastSAM, YOLO

from carton_masked_crops import size_selector, surrounding_surface


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video', 'sam', 'backbone', 'shared', 'baseline', 'candidate'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--frames', type=int, default=90)
    parser.add_argument('--batch-context', action='store_true', help='Batch masked and surrounding crops for the candidate')
    parser.add_argument('--batch-size', type=int, default=32, help='Maximum candidate crop batch size')
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error('--batch-size must be positive')
    if args.frames < 1:
        parser.error('--frames must be positive')
    cap = cv2.VideoCapture(str(args.video))
    frames = []
    try:
        for _ in range(args.frames):
            ok, image = cap.read()
            if not ok:
                raise ValueError(f'Could only decode {len(frames)} frames')
            frames.append(cv2.resize(image, (304, 304), interpolation=cv2.INTER_AREA))
    finally:
        cap.release()

    model = FastSAM(args.sam)
    backbone = YOLO(args.backbone).model.cpu().eval()
    shared = torch.load(args.shared, map_location='cpu', weights_only=True)
    selectors = {}
    for mode in ('baseline', 'candidate'):
        detail = torch.load(getattr(args, mode), map_location='cpu', weights_only=True)
        selectors[mode] = size_selector(backbone, shared, detail, neighbors=True,
                                        batch_context=args.batch_context and mode == 'candidate',
                                        batch_size=args.batch_size if mode == 'candidate' else 32)

    def proposals(frame):
        result, = model.predict(frame, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
        return [] if result.masks is None else list(result.masks.data.numpy() > .5)

    masks = proposals(frames[0])
    torch.set_num_threads(3)
    cv2.setNumThreads(1)
    for select in selectors.values():
        select(frames[0], masks)
    timings = {name: [] for name in selectors}
    mask_counts = dict.fromkeys(selectors, 0)
    identical_frames = 0
    for i, frame in enumerate(frames):
        outputs = {}
        order = reversed(selectors) if i % 2 else selectors
        for name in order:
            start = perf_counter()
            masks = proposals(frame)
            segmented = perf_counter()
            selected = selectors[name](frame, masks)
            classified = perf_counter()
            filtered = [mask for mask in selected if not surrounding_surface(mask, selected)]
            end = perf_counter()
            outputs[name] = filtered
            mask_counts[name] += len(filtered)
            timings[name].append((segmented-start, classified-segmented, end-classified))
        left, right = outputs.values()
        if len(left) == len(right) and all(np.array_equal(a,b) for a,b in zip(left,right)):
            identical_frames += 1
    report = dict(identical_frames=identical_frames, batch_context=args.batch_context, candidate_batch_size=args.batch_size,
                  frames=len(frames), video_sha256=hashlib.sha256(args.video.read_bytes()).hexdigest())
    for name, durations in timings.items():
        durations = np.array(durations)
        totals = durations.sum(axis=1)
        means = durations.mean(axis=0) * 1000
        report[name] = dict(masks=mask_counts[name], fps=round(1/totals.mean(), 2), proposal_ms=round(means[0], 3),
                            classifier_ms=round(means[1], 3), surface_ms=round(means[2], 3),
                            p95_ms=round(np.percentile(totals, 95)*1000, 2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
