"""Export a skeleton-only, frame-scored CAVIAR shop excerpt for Studio."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image
from backend import load
from mall_review import SHA, assign, references, samples
from overlay import render
from studio_review import package_review


def export(source_dir, runtime, output):
    name = 'ShopAssistant1cor'
    source = source_dir / (name + '.mpg')
    annotations = source_dir / 'csa1gt.xml'
    model_hashes = json.loads(Path(__file__).with_name('assets.json').read_text())
    for path, digest in [(source, SHA[source.name]), (annotations, SHA[annotations.name]),
                         *((runtime / n, model_hashes['Runtime/' + n]) for n in ('rtm.zip', 'rtmo.zip'))]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected file: {path.name}')
    output.mkdir(parents=True, exist_ok=False)
    infer = load(runtime)
    refs = references(annotations, name, 1675, all_frames=True)
    indices = range(200, 300, 2)
    rows, layout = [], []
    totals = Counter()
    with TemporaryDirectory(dir=output) as temp:
        video = Path(temp) / 'shop-group.mp4'
        cmd = ['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', '640x480', '-r', '25/2', '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
               '-metadata', 'comment=EC Funded CAVIAR project/IST 2001 37540, https://homepages.inf.ed.ac.uk/rbf/CAVIAR/ | CC BY-SA | skeleton-only rendering',
               '-movflags', '+faststart', str(video)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as writer:
            for index, frame in samples(source, 1675, indices):
                if index not in indices:
                    continue
                poses = infer(frame.resize((640, 480), Image.Resampling.BILINEAR))[-1]
                native = [{j: (x * frame.width / 640, y * frame.height / 480)
                           for j, (x, y) in pose.items()} for pose in poses]
                matched = len(assign(refs[index], native))
                expected = len(refs[index])
                canvas = Image.new('RGB', (640, 480), '#172235')
                count = render(canvas, poses, steady=True, layout=layout)
                rows.append(dict(key=video.stem, i=len(rows), after=count, skeleton_only=True,
                                 reference=expected, tile_matches=matched))
                totals.update(reference=expected, matched=matched, missed=expected-matched,
                              unmatched=count-matched, exactFrames=int(count == matched == expected))
                writer.stdin.write(canvas.tobytes())
        if writer.returncode or len(rows) != len(indices):
            raise ValueError('Incomplete shop group export')
        package_review(video, rows, 640, 480, fps=12.5)
        for path in (video, video.with_suffix('.pose.json')):
            path.replace(output / path.name)
    return dict(frames=len(rows), **totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source_dir', 'runtime', 'output'):
        parser.add_argument(key, type=Path)
    print(json.dumps(export(**vars(parser.parse_args()))))
