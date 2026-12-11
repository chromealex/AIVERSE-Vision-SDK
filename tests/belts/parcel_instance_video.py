"""Generate Studio boxes and exact instance masks for a local parcel video."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

import numpy as np

from parcel_instance_masks import load_model, predict_batch
from parcel_model.timestamps import timeline


def export(source, weights, output, device):
    times = timeline(source)
    model = load_model(weights)
    with source.open('rb') as file:
        digest = hashlib.file_digest(file, 'sha256').hexdigest()
    boxes, masks = [], []
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-i', str(source), '-map', '0:v:0',
           '-vf', 'scale=304:304', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-']
    frame_size = 304 * 304 * 3
    mask_bytes = 0
    limit = 64 * 1024**2
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as reader:
        try:
            while data := reader.stdout.read(8 * frame_size):
                images = np.frombuffer(data, np.uint8).reshape(-1, 304, 304, 3)
                for coords, runs in predict_batch(model, list(images), device):
                    bounds = []
                    for rect, instance in zip(coords, runs, strict=True):
                        if instance:
                            start, length = np.asarray(instance).reshape(-1, 2).T
                            col, row = start % 304, start // 304
                            x, y = int(col.min()), int(row.min())
                            bounds.append([x, y, int((col+length).max())-x, int(row.max())+1-y])
                        else:
                            x, y = np.clip(np.floor(rect[:2]).astype(int), 0, 303)
                            r, b = np.clip(np.ceil(rect[2:]).astype(int), [x+1,y+1], 304)
                            bounds.append([int(x),int(y),int(r-x),int(b-y)])
                    boxes.append(bounds)
                    masks.append(runs)
                    mask_bytes += len(json.dumps(runs, separators=(',', ':')))
                    if mask_bytes > limit:
                        raise ValueError('Studio analysis exceeds 64 MiB')
            if reader.wait() or len(boxes) != len(times):
                raise ValueError('Video timestamps and decoded frames differ')
        finally:
            reader.stdout.close()
            if reader.poll() is None:
                reader.kill()
    payload = dict(format='parcel-304-v1', sha256=digest, us=times, frames=boxes, masks=masks)
    with NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        path.write_text(json.dumps(payload, separators=(',', ':')))
        if path.stat().st_size > limit:
            raise ValueError('Studio analysis exceeds 64 MiB')
        path.replace(output)
    finally:
        path.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'weights', 'output'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--device', default='cpu')
    args = parser.parse_args()
    export(args.source, args.weights, args.output, args.device)
