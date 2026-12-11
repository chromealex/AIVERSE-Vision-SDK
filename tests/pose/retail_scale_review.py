"""Measure group coverage and shoulder placement on uniformly sampled retail frames."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from PIL import Image

from backend import load
from group_sequence import with_side_views
from mall_review import CLIPS, SHA, measure, references


def review(data, runtime, clip, coreml):
    name, annotation, length = next(row for row in CLIPS if row[0] == clip)
    assets = json.loads(Path(__file__).with_name('assets.json').read_text())
    for path, digest in [(data / (name+'.mpg'), SHA[name+'.mpg']),
                         (data / (annotation+'.xml'), SHA[annotation+'.xml']),
                         *((runtime / n, assets['Runtime/'+n]) for n in ('rtm.zip','rtmo.zip'))]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected asset: {path.name}')
    refs = references(data / (annotation+'.xml'), name, length)
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(data/(name+'.mpg')),
           '-vf', "select='eq(mod(n,25),12)',scale=640:480", '-fps_mode', 'passthrough',
           '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    infer = load(runtime, coreml=coreml)
    reports = {mode: {group: Counter() for group in ('empty','single','multiple')}
               for mode in ('default','full','sides','scale')}
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as reader:
        for index, labels in sorted(refs.items()):
            pixels = reader.stdout.read(640*480*3)
            if len(pixels) != 640*480*3:
                raise ValueError(f'Incomplete frame at {index}')
            image = Image.frombytes('RGB',(640,480),pixels)
            group = 'empty' if not labels else 'single' if len(labels)==1 else 'multiple'
            for mode, counts in reports.items():
                if mode in ('default', 'full'):
                    poses = infer(image, compare_agreement=mode == 'full')[-1]
                else:
                    poses = with_side_views(image, infer, True, scale_check=mode == 'scale')
                native = [{joint: tuple((c+.5)*.6-.5 for c in xy) for joint,xy in pose.items()}
                          for pose in poses]
                result = measure(labels, native, half_pixel=True)
                counts[group].update(result, frames=1)
                counts[group]['exact'] += int(result['reference']==result['matched']==result['predicted'])
        if reader.stdout.read(1) or reader.wait():
            raise ValueError('Unexpected frame count or decode failure')
    return reports


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('runtime',type=Path)
    parser.add_argument('--clip',choices=[c[0] for c in CLIPS], default='ShopAssistant1cor')
    parser.add_argument('--coreml',action='store_true')
    print(json.dumps(review(**vars(parser.parse_args())), indent=2))
