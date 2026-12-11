"""Evaluate the frozen Remia carton detector on a decoded 304 px RGB split.

Requires torch, torchvision, transformers==4.57.6, safetensors, NumPy and Pillow.
The local model directory must contain the three pinned data files below from
https://huggingface.co/Nevico/dfine-small-remia-cartons-v2/tree/45bab258749ff82c95c223d3f58920ac7662366b
(Apache-2.0). No Hub code, pickle or network access is required.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image, ImageOps
import torch
from transformers import DFineForObjectDetection, RTDetrImageProcessor

FILES = {
    'model.safetensors': '50ce710d2f7d57ec4dc4132eb6ffce6869a427107e82469a5b559023bb31c832',
    'config.json': 'df7dd87166861392767d8719d5d635cb980cafe37f9bd0627c404b809aec8a09',
    'preprocessor_config.json': '556da62c69adbfaf8628f4c52c7dc137f5f7a7b8d288bfd16683c88baf96e1bc',
}
SIDE = 304


def score(boxes, targets):
    """Match confidence-ordered predictions to unclaimed annotations at IoU >= .50."""
    gt = np.array(targets, dtype=float).reshape(-1, 4)
    if not len(gt):
        return 0
    gt[:, 2:] += gt[:, :2]
    available = np.ones(len(gt), dtype=bool)
    gt_area = np.prod(gt[:, 2:] - gt[:, :2], axis=1)
    for box in boxes:
        inter = np.maximum(0, np.minimum(gt[:, 2:], box[2:]) - np.maximum(gt[:, :2], box[:2])).prod(axis=1)
        union = gt_area + np.prod(box[2:] - box[:2]) - inter
        iou = np.where(available, inter / np.maximum(union, 1e-12), 0)
        index = np.argmax(iou)
        if iou[index] >= .50:
            available[index] = False
    return int(np.count_nonzero(~available))


def ground_truth(folder, names):
    if (folder / 'test.json').is_file():
        return json.loads((folder / 'test.json').read_text())
    rows = json.loads((folder / 'cartons.json').read_text())
    if [r['file_name'] for r in rows] != names:
        raise ValueError('LSCD annotation order does not match the RGB frame order')
    result = []
    for row in rows:
        boxes = []
        scale = np.array([SIDE / row['width'], SIDE / row['height']])
        for instance in row['instances']:
            corners = np.concatenate([np.reshape(poly, (-1, 2)) for poly in instance]) * scale
            lower, upper = corners.min(axis=0), corners.max(axis=0)
            boxes.append([*lower, *(upper - lower)])
        result.append(boxes)
    return result


def evaluate(args):
    for name, digest in FILES.items():
        if hashlib.sha256((args.model / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected model file: {name}')
    torch.set_num_threads(args.threads)
    model, load = DFineForObjectDetection.from_pretrained(
        args.model, local_files_only=True, use_safetensors=True, output_loading_info=True)
    if any(load.values()) or model.config.id2label != {0: 'carton'}:
        raise ValueError(f'Unexpected model parameters or labels: {load}')
    model.eval()
    processor = RTDetrImageProcessor.from_pretrained(args.model, local_files_only=True)
    names = json.loads((args.split / 'names.json').read_text())
    truth = ground_truth(args.split, names)
    if len(names) != len(truth) or len(set(names)) != len(names):
        raise ValueError('Split names and boxes must align')
    images = np.memmap(args.split / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), SIDE, SIDE, 3)
    originals = None
    if args.image_root:
        originals = json.loads((args.split / 'cartons.json').read_text())
        if [row['file_name'] for row in originals] != names:
            raise ValueError('LSCD source names do not match the RGB split order')
    count = min(len(names), args.limit) if args.limit else len(names)
    indices = np.linspace(0, len(names)-1, count, dtype=int)
    totals = dict(images=count, ground_truth=0, matched=0, predictions=0)
    start = time.perf_counter()
    with torch.inference_mode(), args.output.open('w') as stream:
        for index in indices:
            image = Image.fromarray(images[index])
            if originals:
                row = originals[index]
                with Image.open(args.image_root / row['file_name']) as source:
                    expected = (row['width'], row['height'])
                    upright = source if source.size == expected else ImageOps.exif_transpose(source)
                    if upright.size != expected:
                        raise ValueError('Source dimensions disagree with LSCD annotations')
                    # Preserve the SDK's coordinate convention while retaining more pixel detail.
                    image = upright.convert('RGB').resize((800, 800), Image.Resampling.BILINEAR)
            batch = processor(images=image, return_tensors='pt')
            out = model(**batch)
            result = processor.post_process_object_detection(out, threshold=args.threshold, target_sizes=[(SIDE, SIDE)])[0]
            confidence = result['scores'].cpu().numpy()
            order = np.argsort(-confidence, kind='stable')
            boxes = result['boxes'].cpu().numpy()[order].clip(0, SIDE)
            predictions = [{'score':float(confidence[j]), 'xyxy':b.tolist()} for b, j in zip(boxes, order)]
            stream.write(json.dumps({'image':names[index], 'proposals':predictions})+'\n')
            totals['matched'] += score(boxes, truth[index])
            totals['predictions'] += len(boxes)
            totals['ground_truth'] += len(truth[index])
    totals.update(
        threshold=args.threshold, false_positives=totals['predictions']-totals['matched'],
        missed=totals['ground_truth']-totals['matched'], elapsed_seconds=round(time.perf_counter()-start, 2))
    print(json.dumps(totals))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['model','split','output']:
        parser.add_argument(name, type=Path)
    parser.add_argument('--image-root', type=Path, help='LSCD source folder for an additional native-detail run')
    parser.add_argument('--threads', type=int, default=3)
    parser.add_argument('--threshold', type=float, default=.5)
    parser.add_argument('--limit', type=int, help='Evenly spaced smoke-test sample; default is the entire split')
    args = parser.parse_args()
    if args.threads <= 0 or args.limit is not None and args.limit <= 0 or not 0 <= args.threshold <= 1:
        parser.error('Invalid thread count, limit or threshold')
    evaluate(args)
