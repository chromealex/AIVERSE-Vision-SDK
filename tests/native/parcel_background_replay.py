"""Offline diagnostic: verify parcel masks against recent frames from one fixed camera."""
import argparse
from collections import deque
import json
import subprocess
from pathlib import Path

import numpy as np

from parcel_shape_verifier import mask_for, replay


def source_time(name):
    for separator in ('#', '@'):
        source, sep, timestamp = name.rpartition(separator)
        if sep:
            return source, float(timestamp)
    raise ValueError(f'Missing source timestamp in {name}')


def filter_masks(image, runs, history):
    if len(history) < history.maxlen:
        return runs
    background = np.median(np.stack(history), axis=0).astype(np.int16)
    changed = np.max(np.abs(image.astype(np.int16) - background), axis=2) >= 16
    kept = []
    for r in runs:
        mask = mask_for(r).astype(bool)
        if mask.any() and np.count_nonzero(changed & mask) >= .2 * mask.sum():
            kept.append(r)
    return kept


def adjacent_history(video, index, image, stride=1):
    # The sorting reference videos have constant 30 Hz timestamps starting at zero.
    count = min(5, index // stride) + 1
    start = index - (count - 1) * stride
    select = f"select='not(mod(n,{stride}))',scale=304:304"
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-ss', f'{start/30:.9f}', '-i', video,
           '-map', '0:v:0', '-vf', select, '-frames:v', str(count),
           '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    frames = np.frombuffer(subprocess.check_output(cmd), np.uint8).reshape(count, 304, 304, 3)
    if not np.array_equal(frames[-1], image):
        raise ValueError(f'Source pixels differ from {video.name} frame {index}')
    return deque(frames[:-1], maxlen=5)


def process(dataset, predictions, output, sorting_video_root=None, stride=1):
    if stride < 1 or (stride != 1 and not sorting_video_root):
        raise ValueError('Frame stride requires a source video and a positive interval')
    history = deque(maxlen=5)
    previous = None
    with output.open('x') as out:
        for name, image, runs in replay(dataset, predictions):
            source, timestamp = source_time(name)
            if previous is None or previous[0] != source:
                history.clear()
            elif timestamp <= previous[1]:
                raise ValueError('Expected increasing video timestamps')
            if sorting_video_root:
                if '#' not in name or not timestamp.is_integer():
                    raise ValueError('Expected an indexed sorting video frame')
                history = adjacent_history(sorting_video_root/source, int(timestamp), image, stride)
            kept = filter_masks(image, runs, history)
            print(json.dumps(dict(image=name, runs=kept), separators=(',', ':')), file=out)
            history.append(image)
            previous = source, timestamp


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('dataset', 'predictions', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--sorting-video-root', type=Path, help='Use the five adjacent frames from 30 Hz sorting videos')
    parser.add_argument('--stride', type=int, default=1, help='Source frames between background samples')
    process(**vars(parser.parse_args()))
