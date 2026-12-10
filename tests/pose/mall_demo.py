"""Render a fixed anonymized excerpt of the CAVIAR shopping centre evaluation."""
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


def excerpt(source, pool, larger, supplement=None, storefront=False):
    # Consecutive samples at 12.5 fps, including a context frame at each end.
    previous = []
    pending = None
    start, length = (1040,1650) if storefront else (200,1675)
    for i, image in samples(source, length, range(start, start+100, 2)):
        current, weak = detect(image, pool, larger)
        if pending is not None:
            index, frame, poses, proposals = pending
            if start <= index < start+100:
                checked = model.confirm_nearby(poses, proposals, previous, current)
                yield frame, checked if supplement is None else supplement.supplement(frame, checked)
            previous = poses
        pending = i, image, current, weak


def export(assets, folder, output, larger=False, detector=None, storefront=False):
    source = folder/('ThreePastShop1front.mpg' if storefront else 'ShopAssistant1cor.mpg')
    if hashlib.sha256(source.read_bytes()).hexdigest() != SHA[source.name]:
        raise ValueError('Unexpected CAVIAR recording')
    model.root = assets
    model.initialize(True, True, True, True, True)
    supplement = None
    if detector is not None:
        from retail_pose import RetailPose
        supplement = RetailPose(assets,detector,coreml=True)
    command = ['ffmpeg','-nostdin','-v','error','-n','-f','rawvideo','-s','1152x864',
               '-pix_fmt','rgb24','-r','25/2','-i','-','-c:v','libx264','-crf','16',
               '-pix_fmt','yuv420p','-movflags','+faststart','-metadata',
               'comment=EC Funded CAVIAR project/IST 2001 37540, https://homepages.inf.ed.ac.uk/rbf/CAVIAR/ | CC BY-SA | blurred and annotated',str(output)]
    captions = Captions()
    layout = []
    counts = []
    with ThreadPoolExecutor(max_workers=7) as pool, subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        stream = excerpt(source, pool, larger, supplement, storefront)
        for (frame, _), prev, current, following in display_window(stream):
            # Inference sees the original. Suppress facial detail in the entire exported frame.
            background = frame.filter(ImageFilter.GaussianBlur(4)).resize((1152,864), Image.Resampling.BICUBIC)
            poses = [{j:(3*x,3*y) for j,(x,y) in pose.items()} for pose in smooth(prev,current,following)]
            counts.append(render(background, poses, steady=True, layout=layout, captions=captions))
            encoder.stdin.write(background.tobytes())
    if encoder.returncode or len(counts) != 50:
        raise ValueError('Incomplete CAVIAR video')
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--larger', action='store_true')
    parser.add_argument('--retail-detector', type=Path)
    parser.add_argument('--storefront', action='store_true', help='Render the distant shop window scene')
    args = parser.parse_args()
    print(export(args.assets, args.folder, args.output, args.larger, args.retail_detector, args.storefront))
