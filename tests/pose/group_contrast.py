"""Evaluate luminance equalization on anonymized group coverage and empty shop views."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
from PIL import Image

from backend import load
from group_sequence import GROUP_CLIPS, export_windows, group_samples
from mall_review import assign
from tile_review import same


def review(data, runtime, clip):
    name, length, refs, windows = group_samples(data, runtime, clip)
    source = data/(name+'.mpg')
    groups = {i for window in export_windows(source, windows, length) for i in window}
    negatives = {i for i in range(12, length, 25) if not refs[i]}
    ids = sorted(groups | negatives)
    select = '+'.join(f'eq(n\\,{i})' for i in ids)
    cmd = ['ffmpeg', '-v', 'error', '-i', source, '-vf', 'select='+select+',scale=640:480',
           '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    infer = load(runtime)
    equalize = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    counts = {mode:Counter() for mode in ('original','contrast','combined')}
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as stream:
        for i in ids:
            raw = stream.stdout.read(640*480*3)
            frame = Image.frombytes('RGB', (640,480), raw)
            lab = cv2.cvtColor(np.asarray(frame), cv2.COLOR_RGB2LAB)
            lab[:,:,0] = equalize.apply(lab[:,:,0])
            enhanced = Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))
            original, contrast = [infer(view, compare_agreement=True)[-1] for view in (frame, enhanced)]
            combined = list(original)
            for pose in contrast:
                if not any(same(pose, old) for old in combined):
                    combined.append(pose)
            for mode, poses in zip(counts, (original, contrast, combined), strict=True):
                if i in negatives:
                    counts[mode].update(empty_frames=1, empty_predictions=len(poses))
                    continue
                native = [{j: tuple((c+.5)*.6-.5 for c in xy) for j,xy in pose.items()} for pose in poses]
                hits = len(assign(refs[i],native))
                counts[mode].update(group_frames=1, reference=len(refs[i]), matched=hits,
                                    unpaired=len(poses)-hits, complete=int(hits==len(poses)==len(refs[i])))
        if stream.stdout.read(1) or stream.wait():
            raise ValueError('Unexpected decoded frame count or decoder failure')
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data','runtime'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--clip', choices=GROUP_CLIPS, required=True)
    print(json.dumps(review(**vars(parser.parse_args())), indent=2))
