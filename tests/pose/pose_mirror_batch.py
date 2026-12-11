"""Compare paired and serial mirror inference on exactly the same CPU session."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from backend import load
from pose_cpu_threads import frames


def benchmark(data, runtime, threads, concurrent=False):
    images = frames(data, runtime)
    infer = load(runtime, cpu_threads=threads)
    reference = None
    rates = {False: [], True: []}
    with ThreadPoolExecutor(max_workers=1) as pool:
        for enabled in (False, True, True, False):
            options = dict(compare_agreement=True, batch_mirror=enabled and not concurrent,
                           mirror_pool=pool if enabled and concurrent else None)
            infer(images[0], **options)
            start = perf_counter()
            rows = [infer(image, **options) for image in images]
            rates[enabled].append(len(images)/(perf_counter()-start))
            if reference is None:
                reference = rows
            elif rows != reference:
                raise ValueError('Pose coordinates or ordering changed')
    report = dict(frames=len(images), threads=threads, sequential_fps=median(rates[False]), identical=True)
    report['concurrent_fps' if concurrent else 'batched_fps'] = median(rates[True])
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data', 'runtime'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--threads', type=int, default=8)
    parser.add_argument('--concurrent', action='store_true', help='Compare two simultaneous calls to serial inference')
    benchmark(**vars(parser.parse_args()))
