"""Compare paired and serial mirror inference on exactly the same CPU session."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from backend import load
from pose_cpu_threads import frames


def benchmark(data, runtime, threads):
    images = frames(data, runtime)
    infer = load(runtime, cpu_threads=threads)
    reference = None
    rates = {False: [], True: []}
    for batch in (False, True, True, False):
        infer(images[0], compare_agreement=True, batch_mirror=batch)
        start = perf_counter()
        rows = [infer(image, compare_agreement=True, batch_mirror=batch) for image in images]
        rates[batch].append(len(images)/(perf_counter()-start))
        if reference is None:
            reference = rows
        elif rows != reference:
            raise ValueError('Pose coordinates or ordering changed')
    print(json.dumps(dict(frames=len(images), threads=threads, sequential_fps=median(rates[False]),
                          batched_fps=median(rates[True]), identical=True)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data', 'runtime'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--threads', type=int, default=8)
    benchmark(**vars(parser.parse_args()))
