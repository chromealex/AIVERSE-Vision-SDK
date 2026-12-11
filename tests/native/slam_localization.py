"""Measure native proposal alignment on seven fixed, manually boxed SLAM frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

# Frames from fps=25, with visible parcel bounds on the 360 x 202 reference.
# One frame near the middle of each previously annotated crossing interval.
REFERENCE = {18: (144, 158, 54, 24), 49: (162, 164, 40, 17), 80: (160, 157, 56, 27),
             125: (165, 165, 39, 17), 156: (177, 163, 28, 22), 190: (174, 156, 43, 31),
             221: (175, 160, 35, 27)}


def iou(first, second):
    x, y, w, h = first
    a, b, c, d = second
    area = max(0, min(x+w, a+c)-max(x, a)) * max(0, min(y+h, b+d)-max(y, b))
    return area / (w*h + c*d - area)


def review(clip, trace, binary, letterbox=False):
    if hashlib.sha256(clip.read_bytes()).hexdigest() != '994fa9464a9269aa1180f4cb03d37ad91784c239a2238a6388fc1b763bf39725':
        raise ValueError('Unexpected SLAM recording')
    selected = '+'.join(f'eq(n\\,{n})' for n in REFERENCE)
    scale = 'scale=304:171,format=rgb24,pad=304:304:0:66' if letterbox else 'scale=304:304'
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', clip, '-map', '0:v:0',
                                   '-vf', 'fps=25,select='+selected+','+scale,
                                   '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    if len(raw) != len(REFERENCE)*304*304*3:
        raise ValueError('Unexpected frame count')
    def replay(program):
        return map(json.loads, subprocess.check_output([program.resolve()], input=raw).splitlines())
    for (index, box), stages, output in zip(REFERENCE.items(), replay(trace), replay(binary), strict=True):
        target = [v*304/d for v,d in zip(box, (360,202,360,202))]
        if letterbox:
            target[1] = 66 + box[1]*171/202
            target[3] = box[3]*171/202
        def best(boxes):
            return round(max((iou(target, proposal) for proposal in boxes), default=0), 3)
        print(json.dumps(dict(frame=index, raw=best(stages['beforeSuppression']),
                              kept=best(stages['proposals']), accepted=stages['acceptedFrame'],
                              final=best(output['objects']))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('clip', 'trace', 'binary'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--letterbox', action='store_true')
    review(**vars(parser.parse_args()))
