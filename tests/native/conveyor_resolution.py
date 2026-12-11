"""Compare conveyor carton localization across input resolutions on fixed frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from conveyor_motion_audit import CONTROL, SLAM
from slam_localization import REFERENCE, iou

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'belts'))
from parcel_instance_masks import load_model


def checked_inputs(source, weights):
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest not in (SLAM, CONTROL):
        raise ValueError('Expected the pinned SLAM or empty conveyor clip')
    if hashlib.sha256(weights.read_bytes()).hexdigest() != '1b754468b2b5ed53b43c3b366cabf197700a7dc4e6c54a0e347eaf11cd956d8d':
        raise ValueError('Unexpected detail256 checkpoint')
    return digest, load_model(weights)


def review(source, weights):
    digest, model = checked_inputs(source, weights)
    indices = list(REFERENCE) if digest == SLAM else list(range(18, 192, 25))
    selected = '+'.join(f'eq(n\\,{n})' for n in indices)
    probe = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                                     'stream=width,height','-of','json',source])
    stream = json.loads(probe)['streams'][0]
    width, height = stream['width'], stream['height']
    for w,h in [(304,304), (304,round(304*height/width)), (640,640), (width,height)]:
        raw = subprocess.check_output(['ffmpeg','-v','error','-i',source,'-map','0:v:0','-vf',
                                      f'fps=25,select={selected},scale={w}:{h}','-frames:v',str(len(indices)),
                                      '-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','-'])
        frames = np.frombuffer(raw, np.uint8).reshape(len(indices), h, w, 3)
        for size in ([640,1280] if (w,h) == (width,height) else [640]):
            hits, predictions = [], 0
            for index, image in zip(indices, frames, strict=True):
                result, = model.predict(image, imgsz=size, conf=.25, device='cpu', verbose=False)
                boxes = result.boxes.xyxy.cpu().numpy()
                predictions += len(boxes)
                if digest == SLAM:
                    normalized = [(x*360/w, y*202/h, (r-x)*360/w, (b-y)*202/h) for x,y,r,b in boxes]
                    hits.append(float(max((iou(REFERENCE[index], box) for box in normalized), default=0)))
            print(json.dumps(dict(source=[w,h], model_size=size, predictions=predictions,
                                  best_box_iou=[round(v, 3) for v in hits],
                                  matched=sum(v >= .5 for v in hits) if hits else None)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source','weights'):
        parser.add_argument(key, type=Path)
    review(**vars(parser.parse_args()))
