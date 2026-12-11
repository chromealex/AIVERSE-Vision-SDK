"""Evaluate luminance equalization on anonymized group coverage and empty shop views."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from time import perf_counter
from xml.etree import ElementTree

import cv2
import numpy as np
from PIL import Image

from backend import load
from caviar_shoulders import summarize, visible_shoulder
from group_sequence import GROUP_CLIPS, export_windows, group_samples
from mall_review import assign
from tile_review import same


def review(data, runtime, clip):
    name, length, refs, windows = group_samples(data, runtime, clip)
    labels = ElementTree.parse(data/(GROUP_CLIPS[clip][1]+'.xml')).getroot().findall('frame')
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
    observations = {mode:{'left':[], 'right':[]} for mode in counts}
    elapsed = Counter()
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as stream:
        for i in ids:
            raw = stream.stdout.read(640*480*3)
            frame = Image.frombytes('RGB', (640,480), raw)
            start = perf_counter()
            original = infer(frame, compare_agreement=True)[-1]
            middle = perf_counter()
            lab = cv2.cvtColor(np.asarray(frame), cv2.COLOR_RGB2LAB)
            lab[:,:,0] = equalize.apply(lab[:,:,0])
            enhanced = Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))
            contrast = infer(enhanced, compare_agreement=True)[-1]
            enhanced_end = perf_counter()
            combined = list(original)
            for pose in contrast:
                if not any(same(pose, old) for old in combined):
                    combined.append(pose)
            elapsed['combined'] += perf_counter()-start
            elapsed['original'] += middle-start
            elapsed['contrast'] += enhanced_end-middle
            for mode, poses in zip(counts, (original, contrast, combined), strict=True):
                if i in negatives:
                    counts[mode].update(empty_frames=1, empty_predictions=len(poses))
                    continue
                native = [{j: tuple((c+.5)*.6-.5 for c in xy) for j,xy in pose.items()} for pose in poses]
                pairs = assign(refs[i], native)
                hits = len(pairs)
                people = labels[i].findall('objectlist/object')
                for j, (person, row) in enumerate(zip(people, refs[i], strict=True)):
                    height = row['box'][3]-row['box'][1]
                    for side, joint in [('left',5), ('right',6)]:
                        expected = visible_shoulder(person, side)
                        if expected is not None:
                            actual = native[pairs[j]].get(joint) if j in pairs else None
                            observations[mode][side].append((actual, expected, height))
                counts[mode].update(group_frames=1, reference=len(refs[i]), matched=hits,
                                    unpaired=len(poses)-hits, complete=int(hits==len(poses)==len(refs[i])))
        if stream.stdout.read(1) or stream.wait():
            raise ValueError('Unexpected decoded frame count or decoder failure')
    return {mode:dict(counts[mode], inference_fps=round(len(ids)/elapsed[mode],2),
                      shoulders={side:summarize(points) for side,points in observations[mode].items()})
            for mode in counts}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data','runtime'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--clip', choices=GROUP_CLIPS, required=True)
    print(json.dumps(review(**vars(parser.parse_args())), indent=2))
