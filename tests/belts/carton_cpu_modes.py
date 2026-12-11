"""Interleaved CPU timing and mask parity on the annotated moving-carton recording."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter

import cv2
import numpy as np
import torch
from ultralytics import FastSAM, YOLO

from carton_masked_crops import crop_selector, size_selector
from carton_video_resolution import decode
from carton_visible_mask_audit import compare, visible_masks


def signature(masks):
    digest = hashlib.sha256()
    for mask in masks:
        digest.update(np.packbits(mask).tobytes())
    return digest.hexdigest()


def run(args):
    root = Path(__file__).parent
    annotation = json.loads((root / 'cartons-visible-outlines.json').read_text())
    known = json.loads((root / 'parcel-passes.json').read_text())[annotation['source']]['sha256']
    if hashlib.sha256(args.video.read_bytes()).hexdigest() != known:
        raise ValueError('Unexpected video')
    labels = [list(visible_masks(row, *annotation['raster'])) for row in annotation['frames']]
    frames = decode(args.video, annotation['raster'], len(labels))
    cv2.setNumThreads(1)
    sam = FastSAM(args.sam)
    def proposals(frame):
        result, = sam.predict(frame, imgsz=640, conf=.4, iou=.9, retina_masks=True, device='cpu', verbose=False)
        return [] if result.masks is None else list(result.masks.data.cpu().numpy() > .5)

    # Perform lazy predictor setup before fixing process thread counts.
    proposals(frames[0])
    head = torch.load(args.head, map_location='cpu', weights_only=True)
    plain = crop_selector(YOLO(args.backbone).model.cpu().eval(), head)
    if args.shared_head:
        candidate = torch.load(args.shared_head, map_location='cpu', weights_only=True)
        if not candidate.get('shared'):
            raise ValueError('Expected a classifier trained with shared full-frame features')
        shared = crop_selector(YOLO(args.backbone).model.cpu().eval(), candidate)
        mixed = size_selector(YOLO(args.backbone).model.cpu().eval(), candidate, head)
        neighbors = size_selector(YOLO(args.backbone).model.cpu().eval(), candidate, head, neighbors=True)
        modes = [('baseline', 8, plain), ('shared', 8, shared), ('small_crops', 8, mixed),
                 ('neighbors', 8, neighbors)]
    else:
        encoder = YOLO(args.backbone).model.cpu().eval().fuse(verbose=False)
        fused = crop_selector(encoder, head)
        channels_last = YOLO(args.backbone).model.cpu().eval().fuse(verbose=False)
        channels_last.to(memory_format=torch.channels_last)
        packed = crop_selector(channels_last, head)
        modes = [('baseline', 8, plain), ('fused_8', 8, fused), ('fused_3', 3, fused), ('fused_1', 1, fused),
                 ('channels_last_3', 3, packed)]
    times = {key: [] for key, _, _ in modes}
    rows = {key: [] for key in times}
    hashes = {key: [] for key in times}

    for key, threads, select in modes:
        torch.set_num_threads(threads)
        select(frames[0], proposals(frames[0]))
    for repeat in range(3):
        for i, frame in enumerate(frames):
            for offset in range(len(modes)):
                key, threads, select = modes[(i + repeat + offset) % len(modes)]
                torch.set_num_threads(threads)
                start = perf_counter()
                masks = proposals(frame)
                middle = perf_counter()
                selected = select(frame, masks)
                end = perf_counter()
                if torch.get_num_threads() != threads:
                    raise RuntimeError('Unexpected change in CPU thread count')
                times[key].append((middle-start, end-middle))
                fingerprint = signature(selected)
                if repeat == 0:
                    hashes[key].append(fingerprint)
                    rows[key].append(compare(selected, labels[i]))
                elif fingerprint != hashes[key][i]:
                    raise RuntimeError(f'{key}: inconsistent prediction on repeated frame {i}')
    results = {}
    for key, durations in times.items():
        durations = np.array(durations)
        totals = durations.sum(axis=1)
        results[key] = dict(fps=round(1/totals.mean(), 2), p95_ms=round(1000*np.percentile(totals, 95), 2),
                            proposal_ms=round(1000*durations[:,0].mean(), 2),
                            classifier_ms=round(1000*durations[:,1].mean(), 2),
                            identical_frames=sum(a == b for a,b in zip(hashes[key], hashes['baseline'], strict=True)),
                            matches=sum(row['matched'] for row in rows[key]),
                            false_masks=sum(row['proposals']-row['matched'] for row in rows[key]))
    files = ('sam','backbone','head','shared_head') if args.shared_head else ('sam','backbone','head')
    return dict(results=results, samples=len(frames), repeats=3, platform=platform.platform(), torch=torch.__version__,
                weights={k:hashlib.sha256(getattr(args,k).read_bytes()).hexdigest() for k in files},
                timing='Warmed inference only, including CPU proposal extraction and classification on 360 x 202 frames.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('sam','backbone','head','video'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--shared-head', type=Path, help='Compare two trained selectors at the same CPU thread count')
    print(json.dumps(run(parser.parse_args()), indent=2))
