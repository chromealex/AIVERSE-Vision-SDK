"""Score the fixed native-detail pass on the two CAVIAR entrance camera views."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

from PIL import Image
from backend import load
from mall_review import ENTRANCE, ENTRANCE_SHA, references, measure, assign, samples
import tile_review as model


def studio_samples(source):
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source), '-vf',
               r'select=eq(mod(n\,25)\,12),scale=640:480', '-fps_mode', 'passthrough',
               '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    with subprocess.Popen(command, stdout=subprocess.PIPE) as reader:
        while data := reader.stdout.read(640*480*3):
            yield Image.frombytes('RGB', (640, 480), data)
        if reader.wait():
            raise ValueError('Scaled decode failed')


def score_view(folder, name, xml, length, infer):
    source = folder / (name + '.mpg')
    annotations = folder / (xml + '.xml')
    for file in (source, annotations):
        if hashlib.sha256(file.read_bytes()).hexdigest() != ENTRANCE_SHA[file.name]:
            raise ValueError(f'Unexpected asset {file.name}')
    refs = references(annotations, name, length)
    originals = ((i, frame) for i, frame in samples(source, length, refs) if i in refs)
    frames = []
    for (index, image), scaled in zip(originals, studio_samples(source), strict=True):
        base = [{joint: (x*image.width/scaled.width, y*image.height/scaled.height)
                 for joint, (x, y) in pose.items()} for pose in infer(scaled)[1]]
        start = time.perf_counter()
        detailed, _ = model.expanded(image, base, .4)
        seconds = time.perf_counter() - start
        previous = set(assign(refs[index], base))
        current = set(assign(refs[index], detailed))
        frames.append(dict(frame=index, before=measure(refs[index], base, half_pixel=True),
                           after=measure(refs[index], detailed, half_pixel=True),
                           lost=len(previous-current), gained=len(current-previous), extra_seconds=seconds))
    if [f['frame'] for f in frames] != list(refs):
        raise ValueError('Incomplete evaluation')
    return frames


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'front', 'corridor', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    model.root = args.root
    model.initialize(verify_moderate=True)
    infer = load(args.root / 'Runtime')
    result = {}
    for folder, sequence in zip((args.front, args.corridor), ENTRANCE, strict=True):
        frames = score_view(folder, *sequence, infer)
        totals = {mode: {key: sum(row[mode][key] for row in frames) for key in frames[0][mode]}
                  for mode in ('before', 'after')}
        result[sequence[0]] = dict(totals=totals, frames=frames)
        print(sequence[0], totals, flush=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
