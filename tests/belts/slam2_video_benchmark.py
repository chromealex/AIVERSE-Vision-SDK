"""Measure serial CPU parcel processing on the first 120 frames of the pinned SLAM-2 clip."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter

import cv2
import numpy as np

from parcel_instance_masks import load_model, scored_batch


HERE = Path(__file__).resolve().parent


def benchmark(source, weights, output, size):
    with source.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != '688d4ad4f24240153d1b75089f1fbf5480135347472e827ff40b0289e25bf948':
            raise ValueError('Expected the pinned SLAM-2 clip')
    if output.exists():
        raise FileExistsError(output)
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS)
    model = load_model(weights)
    def predict(frame):
        return next(scored_batch(model, [frame], 'cpu', image_size=size, confidence_threshold=.35))
    predict(np.zeros((304, 304, 3), dtype=np.uint8))
    labels = json.loads((HERE/'slam2-visible-reference.json').read_text())['frames']
    indices = {row['index'] for row in labels}
    replay = []
    timings = []
    n_masks = 0
    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*'mp4v'), fps, (960, 540))
    try:
        if not writer.isOpened():
            raise ValueError('Could not open preview writer')
        start = perf_counter()
        for index in range(120):
            frame_start = perf_counter()
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f'Missing frame {index}')
            image = cv2.resize(frame, (304, 304), interpolation=cv2.INTER_AREA)
            ready = perf_counter()
            _, instances, _ = predict(image)
            inferred = perf_counter()
            mask = np.zeros((304, 304), dtype=np.uint8)
            for runs in instances:
                for pos, length in zip(runs[::2], runs[1::2]):
                    mask.flat[pos:pos+length] = 255
            preview = cv2.resize(frame, (960, 540), interpolation=cv2.INTER_AREA)
            visible = cv2.resize(mask, (960, 540), interpolation=cv2.INTER_NEAREST).astype(bool)
            preview[visible] = preview[visible] * .55 + np.array([80, 225, 250]) * .45
            writer.write(preview)
            end = perf_counter()
            timings.append([ready-frame_start, inferred-ready, end-inferred, end-frame_start])
            n_masks += len(instances)
            if index in indices:
                segments = sorted([s,n,j] for j,r in enumerate(instances,1) for s,n in zip(r[::2],r[1::2]))
                replay.append(dict(objects=[None]*len(instances), maskRuns=segments))
    finally:
        writer.release()
        cap.release()
    elapsed = perf_counter() - start
    with tempfile.TemporaryDirectory() as temp:
        data = Path(temp)
        (data/'polygons.json').write_text(json.dumps([r['polygons'] for r in labels]))
        (data/'frames').write_text('\n'.join(map(json.dumps, replay)))
        quality = json.loads(subprocess.check_output(['node', HERE.parent/'native/score_parcels.cjs', data, data/'frames']))
    ms = np.array(timings)*1000
    print(json.dumps(dict(size=size, frames=len(ms), sourceFps=fps, processingFps=len(ms)/elapsed,
                          over40ms=int(sum(ms[:,3]>40)), p95ms=np.percentile(ms[:,3],95),
                          meanMs=dict(zip(['decodeResize','modelAndRuns','overlayAndWrite','frame'], ms.mean(axis=0))),
                          totalMasks=n_masks, labelled=quality['expected'], matched=quality['matched']), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['source','weights','output']:
        parser.add_argument(name, type=Path)
    parser.add_argument('--size', type=int, choices=[512,640], default=512)
    args = parser.parse_args()
    benchmark(args.source, args.weights, args.output, args.size)
