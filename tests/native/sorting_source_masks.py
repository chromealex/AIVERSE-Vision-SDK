"""Export registered 304 and 640 source-detail segmentation replays on sorting video."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'belts'))
from parcel_instance_masks import encode_instances, load_model


def frame(video, index, size):
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-nostdin', '-ss', f'{index / 30:.9f}', '-i', video,
        '-map', '0:v:0', '-vf', f'scale={size}:{size}', '-frames:v', '1',
        '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
    return np.frombuffer(raw, np.uint8).reshape(size, size, 3)


def predict(model, rgb):
    result, = model.predict(np.ascontiguousarray(rgb[..., ::-1]), imgsz=640, conf=.25,
                            retina_masks=True, device='cpu', verbose=False)
    if not len(result.boxes):
        return []
    masks = result.masks.data.cpu().numpy()
    if masks.shape[1:] != rgb.shape[:2]:
        raise ValueError('Unexpected mask resolution')
    normalized = np.stack([cv2.resize(mask.astype(np.uint8), (304, 304),
                                      interpolation=cv2.INTER_NEAREST_EXACT) for mask in masks])
    return encode_instances(normalized.astype(bool), result.boxes.conf.cpu().numpy())


def export(dataset, videos, weights, output):
    names = json.loads((dataset/'names.json').read_text())
    reference = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    model = load_model(weights)
    output.mkdir(exist_ok=False)
    with (output/'304.jsonl').open('x') as low, (output/'640.jsonl').open('x') as high:
        for name, expected in zip(names, reference):
            source, index = name.rsplit('#', 1)
            video = videos/source
            small = frame(video, int(index), 304)
            if not np.array_equal(small, expected):
                raise ValueError(f'Source pixels differ for {name}')
            for stream, rgb in [(low, small), (high, frame(video, int(index), 640))]:
                print(json.dumps(dict(image=name, runs=predict(model, rgb))), file=stream)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('dataset', 'videos', 'weights', 'output'):
        parser.add_argument(key, type=Path)
    export(**vars(parser.parse_args()))
