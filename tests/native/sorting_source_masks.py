"""Export registered 304 and 640 source-detail segmentation replays on sorting video."""
import argparse
from contextlib import ExitStack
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


def original_frame(video, index):
    png = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-nostdin', '-ss', f'{index / 30:.9f}', '-i', video,
        '-map', '0:v:0', '-frames:v', '1', '-pix_fmt', 'rgb24', '-c:v', 'png', '-f', 'image2pipe', '-'])
    bgr = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def predict(model, rgb, confidence=.25):
    result, = model.predict(np.ascontiguousarray(rgb[..., ::-1]), imgsz=640, conf=confidence,
                            retina_masks=True, device='cpu', verbose=False)
    if not len(result.boxes):
        return []
    masks = result.masks.data.cpu().numpy()
    if masks.shape[1:] != rgb.shape[:2]:
        raise ValueError('Unexpected mask resolution')
    normalized = np.stack([cv2.resize(mask.astype(np.uint8), (304, 304),
                                      interpolation=cv2.INTER_NEAREST_EXACT) for mask in masks])
    return encode_instances(normalized.astype(bool), result.boxes.conf.cpu().numpy())


def export(dataset, videos, weights, output, confidence=.25, original=False):
    names = json.loads((dataset/'names.json').read_text())
    reference = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    model = load_model(weights)
    output.mkdir(exist_ok=False)
    with ExitStack() as stack:
        modes = ['304', '640', 'aspect304', 'original'] if original else ['304', '640']
        streams = {key: stack.enter_context((output / f'{key}.jsonl').open('x')) for key in modes}
        for name, expected in zip(names, reference):
            source, index = name.rsplit('#', 1)
            video = videos/source
            index = int(index)
            small = frame(video, index, 304)
            if not np.array_equal(small, expected):
                raise ValueError(f'Source pixels differ for {name}')
            inputs = {'304': small, '640': frame(video, index, 640)}
            if original:
                full = original_frame(video, index)
                h, w = full.shape[:2]
                size = tuple(max(1, round(304 * v / max(w, h))) for v in (w, h))
                inputs.update(aspect304=cv2.resize(full, size, interpolation=cv2.INTER_AREA), original=full)
            for key, rgb in inputs.items():
                print(json.dumps(dict(image=name, runs=predict(model, rgb, confidence))), file=streams[key])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('dataset', 'videos', 'weights', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--confidence', type=float, default=.25)
    parser.add_argument('--original', action='store_true', help='Compare against the original camera aspect and resolution')
    export(**vars(parser.parse_args()))
