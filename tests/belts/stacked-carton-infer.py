"""Run a local single-class segmentation checkpoint on entire LSCD frames."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from parcel_instance_masks import encode_instances, load_model


def run(weights, sample, images, size, output, confidence=.25):
    if not 0 < confidence < 1:
        raise ValueError('Confidence must be between zero and one')
    if size < 32 or size % 32:
        raise ValueError('Inference size must be a positive multiple of 32')
    model = load_model(weights)
    with output.open('w') as stream:
        for row in json.loads((sample / 'cartons.json').read_text()):
            with Image.open(images / row['file_name']) as raw:
                image = ImageOps.exif_transpose(raw).convert('RGB')
                if image.size != (row['width'], row['height']):
                    raise ValueError('Unexpected dimensions')
                view = np.asarray(image.resize((size, size), Image.Resampling.BILINEAR))
            result = model.predict(np.ascontiguousarray(view[:, :, ::-1]), imgsz=size,
                                   conf=confidence, retina_masks=True, device='cpu', verbose=False)[0]
            runs = []
            if result.masks is not None:
                masks = result.masks.data.cpu().numpy()
                if masks.shape != (len(result.boxes), size, size):
                    raise ValueError('Unexpected mask dimensions')
                reduced = np.array([cv2.resize(mask, (304,304), interpolation=cv2.INTER_AREA) >= .5 for mask in masks])
                runs = encode_instances(reduced, result.boxes.conf.cpu().numpy())
            stream.write(json.dumps({'image': row['file_name'], 'runs': runs})+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('weights', 'sample', 'images', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--size', type=int, default=640)
    parser.add_argument('--confidence', type=float, default=.25)
    run(**vars(parser.parse_args()))
