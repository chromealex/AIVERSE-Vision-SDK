"""Measure frame-local group coverage across adjacent frames without persistent identities."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
from time import perf_counter

from PIL import Image

from backend import load
from caviar_shoulders import ADDITIONAL_CLIP, ADDITIONAL_SHA
from mall_review import assign, references


def review(data, runtime, mirror_agreement=False):
    name, annotation, length = ADDITIONAL_CLIP
    for filename, digest in ADDITIONAL_SHA.items():
        if hashlib.sha256((data/filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected file: {filename}')
    assets = json.loads(Path(__file__).with_name('assets.json').read_text())
    for filename in ('rtm.zip', 'rtmo.zip'):
        if hashlib.sha256((runtime/filename).read_bytes()).hexdigest() != assets['Runtime/'+filename]:
            raise ValueError(f'Unexpected weights: {filename}')
    refs = references(data/(annotation+'.xml'), name, length, all_frames=True)
    windows = []
    for third in range(3):
        start = next(i for i in range(length*third//3, length*(third+1)//3-24)
                     if all(len(refs[j]) >= 2 for j in range(i, i+25)))
        windows.append(range(start,start+25))
    expr = '+'.join(f'between(n\\,{w.start}\\,{w.stop-1})' for w in windows)
    cmd = ['ffmpeg','-nostdin','-v','error','-i',str(data/(name+'.mpg')),'-vf',
           'select='+expr+',scale=640:480','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
    infer = load(runtime)
    timings, results = [], []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as reader:
        for window in windows:
            counts = Counter()
            previous = None
            for index in window:
                raw = reader.stdout.read(640*480*3)
                frame = Image.frombytes('RGB',(640,480),raw)
                t = perf_counter()
                poses = infer(frame, compare_agreement=mirror_agreement)[-1]
                timings.append(1000*(perf_counter()-t))
                native = [{joint: tuple((c+.5)*.6-.5 for c in xy) for joint,xy in pose.items()}
                          for pose in poses]
                hits = len(assign(refs[index],native))
                complete = hits == len(refs[index]) == len(poses)
                counts.update(references=len(refs[index]), matched=hits, unpaired=len(poses)-hits,
                              complete=int(complete), consecutive_complete=int(bool(previous and complete)),
                              completeness_changes=int(previous is not None and previous != complete))
                previous = complete
            results.append(dict(first=window.start,last=window.stop-1,**counts))
        if reader.stdout.read(1) or reader.wait():
            raise ValueError('Unexpected decoded frame count or decoder failure')
    return dict(windows=results, median_inference_ms=round(median(timings),2),
                frames_per_inference_second=round(1000*len(timings)/sum(timings),2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data','runtime'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--mirror-agreement', action='store_true')
    print(json.dumps(review(**vars(parser.parse_args())), indent=2))
