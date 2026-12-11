"""Append locally trained carton masks confirmed by a separate box detector."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np
from PIL import Image, ImageOps
import torch
from transformers import DFineForObjectDetection, RTDetrImageProcessor

from parcel_instance_masks import encode_instances, load_model
from remia_carton_proposals import FILES

SIDE = 304
MODEL_SIDE = 640
SPECIALIST_SHA = 'a9a20a02503d30dbfd76c57282f35f0e5bf5cea3eb28a2ffc8b6d25ff868c8ee'


def agrees(box, others):
    if not len(others):
        return False
    intersection = np.prod(np.maximum(0, np.minimum(box[2:], others[:, 2:]) -
                                       np.maximum(box[:2], others[:, :2])), axis=1)
    union = np.prod(box[2:]-box[:2]) + np.prod(others[:, 2:]-others[:, :2], axis=1) - intersection
    return np.any((union > 0) & (intersection >= .50 * union))


def augment(runs, result, confirmations, counts):
    occupied = np.zeros(SIDE * SIDE, bool)
    for instance in runs:
        for start, length in zip(instance[::2], instance[1::2], strict=True):
            if start < 0 or length <= 0 or start+length > occupied.size or occupied[start:start+length].any():
                raise ValueError('Invalid or overlapping baseline mask run')
            occupied[start:start+length] = True
    occupied = occupied.reshape(SIDE, SIDE)
    combined = runs.copy()
    if result.masks is None:
        return combined
    confidence = result.boxes.conf.cpu().numpy()
    boxes = result.boxes.xyxy.cpu().numpy()
    masks = result.masks.data.cpu().numpy()
    for i in np.argsort(-confidence, kind='stable'):
        if confidence[i] < .85:
            continue
        counts['specialist'] += 1
        if not agrees(boxes[i], confirmations):
            continue
        counts['confirmed'] += 1
        mask = cv2.resize(masks[i], (SIDE, SIDE), interpolation=cv2.INTER_AREA) >= .5
        visible = mask & ~occupied
        if not visible.any() or 5*np.count_nonzero(mask & occupied) > np.count_nonzero(mask):
            continue
        counts['added'] += 1
        combined.extend(encode_instances(visible[None], np.array([confidence[i]])))
        occupied |= visible
    return combined


def run(args):
    if hashlib.sha256(args.specialist.read_bytes()).hexdigest() != SPECIALIST_SHA:
        raise ValueError('Expected the locally trained LSCD transfer checkpoint')
    for name, digest in FILES.items():
        if hashlib.sha256((args.remia / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected D-FINE data file: {name}')
    torch.set_num_threads(2)
    specialist = load_model(args.specialist)
    dfine, loading = DFineForObjectDetection.from_pretrained(
        args.remia, local_files_only=True, use_safetensors=True, output_loading_info=True)
    if any(loading.values()) or dfine.config.id2label != {0:'carton'}:
        raise ValueError('Model state or labels do not match the carton detector')
    dfine.eval()
    processor = RTDetrImageProcessor.from_pretrained(args.remia, local_files_only=True)
    names = json.loads((args.split / 'names.json').read_text())
    frames = None
    if not args.image_root:
        frames = np.memmap(args.split / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),SIDE,SIDE,3)
    args.output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.baseline, args.output/'baseline.jsonl')
    counts = dict(specialist=0, confirmed=0, added=0)
    with args.baseline.open() as base, (args.output/'combined.jsonl').open('w', buffering=1) as stream, torch.inference_mode():
        for i, (name, line) in enumerate(zip(names, base, strict=True)):
            before = json.loads(line)
            if name != before['image']:
                raise ValueError('Baseline name and frame name differ')
            if args.image_root:
                with Image.open(args.image_root / name) as raw:
                    rgb = ImageOps.exif_transpose(raw).convert('RGB')
            else:
                rgb = Image.fromarray(frames[i])
            square = rgb.resize((MODEL_SIDE, MODEL_SIDE), Image.Resampling.BILINEAR)
            bgr = np.ascontiguousarray(np.asarray(square)[:, :, ::-1])
            result = specialist.predict(bgr, imgsz=MODEL_SIDE, conf=float(np.nextafter(np.float32(.85),np.float32(0))), device='cpu',
                                        retina_masks=True, verbose=False)[0]
            confirmations = np.empty((0, 4))
            if len(result.boxes):
                batch = processor(images=square, return_tensors='pt', do_resize=False, do_pad=False)
                if tuple(batch['pixel_values'].shape) != (1,3,MODEL_SIDE,MODEL_SIDE):
                    raise ValueError('Unexpected D-FINE input size')
                output = dfine(**batch)
                boxes = processor.post_process_object_detection(
                    output, threshold=0, target_sizes=[(MODEL_SIDE, MODEL_SIDE)])[0]
                confirmations = boxes['boxes'][boxes['scores'] >= .50].cpu().numpy().clip(0,MODEL_SIDE)
            combined = augment(before['runs'],result,confirmations,counts)
            stream.write(json.dumps({'image':name,'runs':combined}, separators=(',',':'))+'\n')

    (args.output/'counts.json').write_text(json.dumps(counts)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('specialist','remia','split','baseline','output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--image-root', type=Path, help='Original LSCD RGB images')
    run(parser.parse_args())
