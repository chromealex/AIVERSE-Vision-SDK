"""Time identical offline inferences with different ONNX CPU thread counts."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
from time import perf_counter

from PIL import Image

from backend import load
from group_sequence import group_samples, GROUP_CLIPS


def frames(data, runtime):
    result = []
    for clip in GROUP_CLIPS:
        name, _, _, windows = group_samples(data, runtime, clip)
        indices = [window[offset] for window in windows for offset in (0, 12, 24)]
        select = '+'.join(f'eq(n\\,{i})' for i in indices)
        command = ['ffmpeg', '-v', 'error', '-i', data/(name+'.mpg'), '-vf', 'select='+select+',scale=640:480',
                   '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
        raw = subprocess.check_output(command)
        size = 640*480*3
        if len(raw) != size*len(indices):
            raise ValueError('Incomplete test frames')
        result.extend(Image.frombytes('RGB', (640,480), raw[i:i+size]) for i in range(0,len(raw),size))
    return result


def benchmark(data, runtime):
    images = frames(data, runtime)
    expected = None
    rates = {}
    for threads in (4,2,8,1,1,8,2,4):
        infer = load(runtime, cpu_threads=threads)
        infer(images[0], compare_agreement=True)
        start = perf_counter()
        poses = [infer(image, compare_agreement=True)[-1] for image in images]
        rate = len(images)/(perf_counter()-start)
        del infer
        digest = hashlib.sha256(json.dumps(poses, sort_keys=True).encode()).hexdigest()
        if expected is None:
            expected = digest
        if digest != expected:
            raise ValueError(f'Pose output changed with {threads} threads')
        rates.setdefault(threads, []).append(rate)
        print(f'{threads} threads: {rate:.2f} frames/s', flush=True)
    print(json.dumps(dict(frames=len(images), sha256=expected,
                          median_fps={k:round(median(v),2) for k,v in rates.items()})))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data','runtime'):
        parser.add_argument(key, type=Path)
    benchmark(**vars(parser.parse_args()))
