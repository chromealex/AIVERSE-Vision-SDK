"""Export a trained parcel segmentation model's predictions for the SDK mask audit."""
import argparse
import json
from pathlib import Path

import numpy as np
from ultralytics import YOLO


def encode_instances(masks, confidence):
    occupied = np.zeros(masks.shape[1:], dtype=bool)
    instances = []
    for index in np.argsort(-confidence, kind='stable'):
        visible = masks[index] & ~occupied
        occupied |= visible
        # The SDK represents one owner per pixel. Keep empty predictions in the audit.
        # Each row has an extra edge at its right boundary. Its transitions
        # alternate start/end, including runs that cover an entire row.
        height, width = visible.shape
        edges = np.empty((height, width + 1), dtype=bool)
        edges[:, 0] = visible[:, 0]
        np.not_equal(visible[:, :-1], visible[:, 1:], out=edges[:, 1:-1])
        edges[:, -1] = visible[:, -1]
        transitions = np.flatnonzero(edges)
        starts, ends = transitions[::2], transitions[1::2]
        runs = np.column_stack((starts - starts // (width + 1), ends - starts))
        instances.append(runs.ravel().tolist())
    return instances


def load_model(weights):
    model = YOLO(weights)
    if model.task != 'segment' or len(model.names) != 1:
        raise ValueError('Expected single-category segmentation weights for the parcel benchmark')
    return model


def scored_batch(model, images, device, *, image_size=320, confidence_threshold=.25, nms_iou=None):
    options = {} if nms_iou is None else dict(iou=nms_iou)
    results = model.predict(images, imgsz=image_size, conf=confidence_threshold, retina_masks=True, device=device, verbose=False, **options)
    for result in results:
        if not len(result.boxes):
            yield [], [], []
            continue
        masks = result.masks.data.cpu().numpy().astype(bool)
        if masks.shape != (len(result.boxes), 304, 304):
            raise ValueError('Mask and source dimensions differ')
        confidence = result.boxes.conf.cpu().numpy()
        order = np.argsort(-confidence, kind='stable')
        coords = result.boxes.xyxy.cpu().numpy()[order]
        yield coords, encode_instances(masks, confidence), confidence[order]


def predict_batch(model, images, device, *, image_size=320, confidence_threshold=.25, nms_iou=None):
    for coords, runs, _ in scored_batch(model, images, device, image_size=image_size,
                                        confidence_threshold=confidence_threshold, nms_iou=nms_iou):
        yield coords, runs


def export(weights, dataset, output, device, *, image_size=320, confidence_threshold=.25, nms_iou=None):
    model = load_model(weights)
    names = json.loads((dataset / 'names.json').read_text())
    images = np.memmap(dataset / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    with output.open('w') as stream:
        for i in range(0, len(names), 8):
            bgr = [np.ascontiguousarray(rgb[:, :, ::-1]) for rgb in images[i:i+8]]
            batch = predict_batch(model, bgr, device, image_size=image_size,
                                  confidence_threshold=confidence_threshold, nms_iou=nms_iou)
            for name, (_, runs) in zip(names[i:i+8], batch, strict=True):
                stream.write(json.dumps(dict(image=name, runs=runs)) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('weights', 'dataset', 'output'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--image-size', type=int, default=320)
    parser.add_argument('--confidence', type=float, default=.25)
    parser.add_argument('--nms-iou', type=float, help='Box overlap threshold for suppression in this replay')
    args = parser.parse_args()
    if args.nms_iou is not None and not 0 <= args.nms_iou <= 1:
        parser.error('Expected --nms-iou between zero and one')
    if args.image_size <= 0 or not 0 <= args.confidence <= 1:
        parser.error('Expected a positive image size and confidence between zero and one')
    export(args.weights, args.dataset, args.output, args.device, image_size=args.image_size,
           confidence_threshold=args.confidence, nms_iou=args.nms_iou)
