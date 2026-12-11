"""Time two parcel_rasters executables on identical input and verify exact output."""
import argparse
import hashlib
from pathlib import Path
import statistics
import subprocess
import time


def compare(before, after, rgb):
    stride = 304 * 304 * 3
    frames, remainder = divmod(rgb.stat().st_size, stride)
    if not frames or remainder:
        raise ValueError('Expected complete 304-square RGB frames')
    timings = {'before': [], 'after': []}
    reference = None
    for name in ('before', 'after', 'after', 'before', 'before', 'after'):
        binary = before if name == 'before' else after
        with rgb.open('rb') as stream:
            start = time.perf_counter()
            result = subprocess.run([binary.resolve()], stdin=stream, stdout=subprocess.PIPE, check=True)
            elapsed = time.perf_counter() - start
        if result.stdout.count(b'\n') != frames:
            raise ValueError(f'{name} returned a different number of rows')
        digest = hashlib.sha256(result.stdout).hexdigest()
        if reference is None:
            reference = digest
        elif digest != reference:
            raise ValueError('Predicted boxes or instance mask runs differ')
        timings[name].append(elapsed)
    for name, durations in timings.items():
        median = statistics.median(durations)
        print(f'{name}: {frames} frames in {median:.3f}s (median), {frames/median:.1f} frames/s')
    print(f'Identical output SHA-256: {reference}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('before', 'after', 'rgb'):
        parser.add_argument(key, type=Path)
    compare(**vars(parser.parse_args()))
