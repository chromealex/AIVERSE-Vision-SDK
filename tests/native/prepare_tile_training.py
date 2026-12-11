"""Decode one augmentation per training image, excluding validation/test source stems."""
import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile


def training_images(entries):
    images = sorted(n for n in entries if n.startswith('images/') and n.endswith('.jpg'))
    def stem(name):
        return Path(name).name.split('.rf.')[0]

    held = {stem(n) for n in images if n.startswith(('images/test/', 'images/val/'))}
    groups = {}
    for name in images:
        if name.startswith('images/train/') and stem(name) not in held:
            groups.setdefault(stem(name), name)
    if not groups:
        raise ValueError('No training images')
    return list(groups.values())


def prepare(archive, output):
    output.mkdir(exist_ok=False)
    with ZipFile(archive) as source:
        names = training_images(source.namelist())
        polygons = []
        cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-f', 'image2pipe', '-c:v', 'mjpeg', '-i', '-',
               '-vf', 'scale=304:304', '-pix_fmt', 'rgb24', '-f', 'rawvideo', str(output/'test.rgb')]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as decoder:
            for name in names:
                decoder.stdin.write(source.read(name))
                label = name.replace('images/', 'labels/', 1)[:-3] + 'txt'
                polygons.append([[304*float(v) for v in line.split()[1:]] for line in source.read(label).splitlines()])
            decoder.stdin.close()
            if decoder.wait():
                raise RuntimeError('Decode failed')
        if (output/'test.rgb').stat().st_size != len(names)*304*304*3:
            raise ValueError('Unexpected decoded frame count')
        for filename, rows in [('names.json', names), ('polygons.json', polygons)]:
            (output/filename).write_text(json.dumps(rows))
        print(len(names), 'distinct training images', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    prepare(**vars(parser.parse_args()))
