"""Render and score the same anonymous poses on a fixed multi-person shop excerpt."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

from PIL import Image, ImageFilter
from ultralytics import YOLO
from captions import Captions
from display_filter import display_window, smooth
from mall_review import SHA, references, measure
from overlay import render
from single_pass_pose_audit import DIGESTS, visible_poses, tile_supplement, confirmed_poses, load_verifier


def export(weights, folder, output, report, device='cpu', batch_size=1, tiles=False, verifier_weights=None):
    name = 'ThreePastShop2front'
    video, xml = folder / (name + '.mpg'), folder / 'f3ps2gt.xml'
    for path in (video, xml):
        if hashlib.sha256(path.read_bytes()).hexdigest() != SHA[path.name]:
            raise ValueError(f'Unexpected asset {path.name}')
    if hashlib.sha256(weights.read_bytes()).hexdigest() not in DIGESTS:
        raise ValueError('Unexpected pose checkpoint')
    refs = references(xml, name, 1521, stride=1, offset=0)
    model = YOLO(weights)
    verifier = load_verifier(verifier_weights)
    start, stop = 500, 600
    decode = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-vf',
              f'trim=start_frame={start}:end_frame={stop}', '-fps_mode', 'passthrough',
              '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    metadata = ('EC Funded CAVIAR project/IST 2001 37540, https://homepages.inf.ed.ac.uk/rbf/CAVIAR/'
                ' | CC BY-SA | blurred and annotated')
    rows, layout, captions = [], [], Captions()
    begin = perf_counter()
    with TemporaryDirectory(dir=output.parent) as tmp:
        movie = Path(tmp) / 'review.mp4'
        encode = ['ffmpeg', '-nostdin', '-v', 'error', '-f', 'rawvideo', '-s', '1152x864',
                  '-pix_fmt', 'rgb24', '-r', '25', '-i', '-', '-c:v', 'libx264', '-crf', '16',
                  '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-metadata', 'comment='+metadata, str(movie)]
        with subprocess.Popen(decode, stdout=subprocess.PIPE) as reader, subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
            def frames():
                for first in range(start, stop, batch_size):
                    indices = range(first, min(first + batch_size, stop))
                    images = [Image.frombytes('RGB', (384, 288), reader.stdout.read(384*288*3))
                              for _ in indices]
                    results = model.predict(images, imgsz=1280, conf=.05 if verifier else .25, device=device, verbose=False)
                    for index, image, result in zip(indices, images, results, strict=True):
                        poses = confirmed_poses(image, result, verifier, 1280, device) if verifier else visible_poses(result)
                        if tiles:
                            poses = tile_supplement(model, image, poses, device)
                        yield index, image, poses
            for (index, image, _), prev, raw, following in display_window(frames()):
                shown = smooth(prev, raw, following)
                frame = image.filter(ImageFilter.GaussianBlur(4)).resize((1152,864), Image.Resampling.BICUBIC)
                scaled = [{j: (3*x, 3*y) for j, (x,y) in pose.items()} for pose in shown]
                count = render(frame, scaled, steady=True, layout=layout, captions=captions, joint_label="Joints")
                if count != len(shown):
                    raise ValueError('Rendered pose count differs from audit')
                rows.append(dict(frame=index, **measure(refs[index], shown, half_pixel=True)))
                writer.stdin.write(frame.tobytes())
            writer.stdin.close()
            if reader.stdout.read(1) or reader.wait() or writer.wait():
                raise RuntimeError('Unexpected decoder or encoder output')
        movie.replace(output)
    elapsed = perf_counter()-begin
    totals = {k: sum(row[k] for row in rows) for k in rows[0] if k != 'frame'}
    report.write_text(json.dumps(dict(source=video.name, weights=weights.name, device=device, batchSize=batch_size, tiles=tiles, verified=bool(verifier), frames=rows, totals=totals,
                                      exportSeconds=elapsed, exportFps=len(rows)/elapsed), indent=2)+'\n')
    print(totals, elapsed, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights','folder','output','report'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--device', choices=('cpu', 'mps'), default='cpu')
    parser.add_argument('--batch-size', type=int, choices=(1, 4), default=1)
    parser.add_argument('--tiles', action='store_true')
    parser.add_argument('--verifier-weights', type=Path)
    export(**vars(parser.parse_args()))
