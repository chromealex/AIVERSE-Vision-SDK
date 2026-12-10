"""Render a fixed anonymized excerpt of the CAVIAR corridor evaluation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import subprocess

from PIL import Image, ImageFilter
from captions import Captions
from display_filter import display_window, smooth
from mall_review import SHA, detect, model, samples
from overlay import render


def excerpt(source, pool, larger):
    # Consecutive samples at 12.5 fps, including a context frame at each end.
    previous = []
    pending = None
    for i, image in samples(source, 1675, range(200, 300, 2)):
        current, weak = detect(image, pool, larger)
        if pending is not None:
            index, frame, poses, proposals = pending
            if 200 <= index < 300:
                checked = model.confirm_nearby(poses, proposals, previous, current)
                yield frame, checked
            previous = poses
        pending = i, image, current, weak


def export(assets, folder, output, larger=False):
    source = folder/'ShopAssistant1cor.mpg'
    if hashlib.sha256(source.read_bytes()).hexdigest() != SHA[source.name]:
        raise ValueError('Unexpected corridor recording')
    model.root = assets
    model.initialize(True, True, True, True, True)
    command = ['ffmpeg','-nostdin','-v','error','-n','-f','rawvideo','-s','1152x864',
               '-pix_fmt','rgb24','-r','25/2','-i','-','-c:v','libx264','-crf','16',
               '-pix_fmt','yuv420p','-movflags','+faststart','-metadata',
               'comment=EC Funded CAVIAR project/IST 2001 37540, https://homepages.inf.ed.ac.uk/rbf/CAVIAR/ | CC BY-SA | blurred and annotated',str(output)]
    captions = Captions()
    layout = []
    counts = []
    with ThreadPoolExecutor(max_workers=7) as pool, subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        stream = excerpt(source, pool, larger)
        for (frame, _), prev, current, following in display_window(stream):
            # Inference sees the original. Suppress facial detail in the entire exported frame.
            background = frame.filter(ImageFilter.GaussianBlur(4)).resize((1152,864), Image.Resampling.BICUBIC)
            poses = [{j:(3*x,3*y) for j,(x,y) in pose.items()} for pose in smooth(prev,current,following)]
            counts.append(render(background, poses, steady=True, layout=layout, captions=captions))
            encoder.stdin.write(background.tobytes())
    if encoder.returncode or len(counts) != 50:
        raise ValueError('Incomplete corridor video')
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--larger', action='store_true')
    args = parser.parse_args()
    print(export(args.assets, args.folder, args.output, args.larger))
