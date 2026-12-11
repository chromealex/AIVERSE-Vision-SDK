"""Measure continuous crossing events for two parcel model input scales."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from conveyor_resolution import SLAM, checked_inputs
from slam_localization import iou


def predictions(model, source, side, count):
    command = ['ffmpeg', '-v', 'error', '-i', source, '-map', '0:v:0', '-vf',
               f'fps=25,scale={side}:{side}', '-frames:v', str(count),
               '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-']
    frames = []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as stream:
        try:
            while data := stream.stdout.read(side*side*3):
                image = np.frombuffer(data, np.uint8).reshape(side,side,3)
                result, = model.predict(image, imgsz=640, conf=.25, device='cpu', verbose=False)
                boxes = result.boxes.xyxy.cpu().numpy() * (304/side)
                frames.append([(float(x),float(y),float(r-x),float(b-y)) for x,y,r,b in boxes])
        finally:
            stream.stdout.close()
    if stream.returncode or len(frames) != count:
        raise ValueError('Incomplete 25 fps replay')
    return frames


def review(source, weights):
    digest, model = checked_inputs(source, weights)
    count = 250 if digest == SLAM else 193
    small = predictions(model, source, 304, count)
    large = predictions(model, source, 640, count)
    combined = [a + [box for box in b if all(iou(box, original) < .5 for original in a)]
                for a,b in zip(small, large, strict=True)]
    payload = dict(positive=digest == SLAM, series={'304':small, '640':large, 'combined':combined})
    subprocess.run(['node', Path(__file__).with_name('score_scale_count.cjs')],
                   input=json.dumps(payload).encode(), check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source','weights'):
        parser.add_argument(key, type=Path)
    review(**vars(parser.parse_args()))
