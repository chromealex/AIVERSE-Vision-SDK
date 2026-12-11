"""Generate a Studio review from a local video using the native C++ segmenter."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'belts'))
from parcel_model.timestamps import timeline

LIMIT = 64 * 1024**2
SIDE = 304


def studio_instances(frame):
    boxes = frame['objects']
    masks = [[] for _ in boxes]
    for start, length, owner in frame['maskRuns']:
        if not (1 <= owner <= len(boxes) and length > 0 and 0 <= start < start + length <= SIDE**2):
            raise ValueError('Invalid native instance mask')
        while length:
            count = min(length, SIDE - start % SIDE)
            masks[owner-1].extend([start, count])
            start += count
            length -= count
    # The refiner can extend beyond the detector proposal. Studio requires
    # every mask pixel to lie inside its display box, so preserve both extents.
    for i, runs in enumerate(masks):
        x, y, w, h = boxes[i]
        right, bottom = x+w, y+h
        for start, n in zip(runs[::2], runs[1::2]):
            row, col = divmod(start, SIDE)
            x, y = min(x,col), min(y,row)
            right, bottom = max(right,col+n), max(bottom,row+1)
        boxes[i] = [x, y, right-x, bottom-y]
    return boxes, masks


def export(source, binary, output, workers=1, printed_cartons=False, trained_model=False):
    if output.resolve() in {source.resolve(), binary.resolve()}:
        raise ValueError('Choose a separate output file')
    if workers not in range(1, 9):
        raise ValueError('Expected 1 to 8 workers')
    analyzer_cmd = [str(binary.resolve())]
    if trained_model:
        if workers != 1 or printed_cartons:
            raise ValueError('Native replay options are incompatible with trained weights')
        analyzer_cmd = [sys.executable, Path(__file__).with_name('trained_parcel_rasters.py'), binary.resolve()]
    if workers > 1:
        analyzer_cmd.extend(['--workers', str(workers)])
    if printed_cartons:
        analyzer_cmd.append('--printed-cartons')
    times = timeline(source)
    with source.open('rb') as file:
        digest = hashlib.file_digest(file, 'sha256').hexdigest()
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-i', str(source), '-map', '0:v:0', '-vf', 'scale=304:304',
           '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        dest, mask_file = Path(temp)/'analysis', Path(temp)/'masks'
        with dest.open('wb') as body, mask_file.open('wb+') as masks:
            header = dict(format='parcel-304-v1', sha256=digest, us=times)
            body.write(json.dumps(header,separators=(',',':')).encode()[:-1]+b',"frames":[')
            count = 0
            with subprocess.Popen(cmd,stdout=subprocess.PIPE) as decoder:
                try:
                    with subprocess.Popen(analyzer_cmd,stdin=decoder.stdout,stdout=subprocess.PIPE) as analyzer:
                        decoder.stdout.close()
                        try:
                            for raw in analyzer.stdout:
                                boxes, instances = studio_instances(json.loads(raw))
                                if count:
                                    body.write(b',')
                                    masks.write(b',')
                                body.write(json.dumps(boxes,separators=(',',':')).encode())
                                masks.write(json.dumps(instances,separators=(',',':')).encode())
                                count += 1
                                if body.tell()+masks.tell()+12 > LIMIT:
                                    raise ValueError('Analysis exceeds the Studio 64 MiB limit')
                            if analyzer.wait():
                                raise RuntimeError('Native parcel inference failed')
                        finally:
                            if analyzer.poll() is None:
                                analyzer.kill()
                    if decoder.wait() or count != len(times):
                        raise ValueError('Decoded frame count and presentation timestamps differ')
                finally:
                    if decoder.poll() is None:
                        decoder.kill()
            body.write(b'],"masks":[')
            masks.seek(0)
            while chunk := masks.read(65536):
                body.write(chunk)
            body.write(b']}')
        dest.replace(output)
    print(f'{count} frames, {output.stat().st_size} bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','binary','output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--workers', type=int, choices=range(1, 9), default=1,
                        help='Maximum simultaneous native frames during offline export')
    parser.add_argument('--printed-cartons', action='store_true', help='Include verified printed cartons')
    parser.add_argument('--trained-model', action='store_true',
                        help='Use single-category parcel segmentation weights in place of the native executable')
    export(**vars(parser.parse_args()))
