"""Time single-frame parcel segmentation and check pixel ownership across thread counts."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from parcel_instance_masks import load_model, scored_batch


def benchmark(weights, dataset, sample_count, threads, image_size=640):
    names = json.loads((dataset / 'names.json').read_text())
    if not 1 <= sample_count <= len(names) or any(t < 1 for t in threads):
        raise ValueError('Expected available sample count and positive thread counts')
    if image_size <= 0 or image_size % 32:
        raise ValueError('Expected network size to be a positive multiple of 32')
    source = np.memmap(dataset / 'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    indices = np.linspace(0, len(names) - 1, sample_count, dtype=int)
    frames = [np.ascontiguousarray(source[i, :, :, ::-1]) for i in indices]
    model = load_model(weights)

    def predict(frame):
        (_, runs, _), = scored_batch(model, [frame], 'cpu', image_size=image_size, confidence_threshold=.35)
        return runs

    predict(frames[0])  # Initialize the backend before setting intra-op threads.
    default = torch.get_num_threads()
    reference = None
    for workers in [default, *threads, *reversed(threads), default]:
        torch.set_num_threads(workers)
        predict(frames[0])
        started = time.perf_counter()
        masks = [predict(frame) for frame in frames]
        elapsed = time.perf_counter() - started
        digest = hashlib.sha256(json.dumps(masks, separators=(',', ':')).encode()).hexdigest()
        if reference is None:
            reference = digest
        print(json.dumps(dict(defaultThreads=default, imageSize=image_size, threads=workers, frames=len(frames),
                              fps=len(frames)/elapsed, maskDigest=digest, sameMasks=digest == reference)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--frames', type=int, default=24)
    parser.add_argument('--image-size', type=int, default=640)
    parser.add_argument('--threads', type=int, nargs='+', default=[2, 4, 6])
    args = parser.parse_args()
    benchmark(args.weights, args.dataset, args.frames, args.threads, args.image_size)
