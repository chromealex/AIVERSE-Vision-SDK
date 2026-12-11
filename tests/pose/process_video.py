"""Generate a local skeleton-only Studio review from a video with FFmpeg and RTMO."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image

from backend import load
from overlay import render
from studio_review import package_review


def decoded_images(stream):
    # FFmpeg's P6 header supplies the dimensions after autorotation and scaling.
    while header := stream.readline(16):
        if header != b'P6\n':
            raise ValueError('Invalid FFmpeg image header')
        width, height = map(int, stream.readline(32).split())
        if not (0 < width <= 640 and 0 < height <= 640) or stream.readline(16) != b'255\n':
            raise ValueError('Invalid FFmpeg frame dimensions or depth')
        size = width * height * 3
        data = stream.read(size)
        if len(data) != size:
            raise ValueError('Incomplete RGB frame')
        yield Image.frombytes('RGB', (width, height), data)


def fit_joints(poses, source, canvas):
    factor = min(canvas[0] / source[0], canvas[1] / source[1])
    dx = (canvas[0] - source[0] * factor) / 2
    dy = (canvas[1] - source[1] * factor) / 2
    return [{joint: (round(dx + x * factor), round(dy + y * factor))
             for joint, (x, y) in pose.items()} for pose in poses]


def process(source, runtime, output, *, mirror_agreement=False, candidate_counts=False):
    if not output.name.endswith('.pose.json'):
        raise ValueError('Choose an output filename ending in .pose.json')
    source = source.resolve(strict=True)
    digests = json.loads(Path(__file__).with_name('assets.json').read_text())
    for name in ('rtmo.zip', 'rtm.zip'):
        if hashlib.sha256((runtime / name).read_bytes()).hexdigest() != digests['Runtime/' + name]:
            raise ValueError('Unexpected model archive: ' + name)
    infer = load(runtime)
    width, height, fps = 640, 480, 12
    # The optional mirror recovery was validated with a padded canvas. Larger
    # portrait inputs produce extra poses on the empty-scene control in that mode.
    resize = ('scale=640:480:force_original_aspect_ratio=decrease,pad=640:480:(ow-iw)/2:(oh-ih)/2'
              if mirror_agreement else 'scale=640:640:force_original_aspect_ratio=decrease')
    decode = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source), '-map', '0:v:0',
              '-vf', 'fps=12,' + resize,
              '-pix_fmt', 'rgb24', '-c:v', 'ppm', '-f', 'image2pipe', 'pipe:1']
    rows = []
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        video = Path(tmp) / (output.name[:-len('.pose.json')] + '.mp4')
        encode = ['ffmpeg', '-nostdin', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                  '-s', '640x480', '-r', str(fps), '-i', 'pipe:0', '-c:v', 'libx264',
                  '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(video)]
        with subprocess.Popen(decode, stdout=subprocess.PIPE) as reader, subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
            try:
                for frame in decoded_images(reader.stdout):
                    if len(rows) >= 10000:
                        raise ValueError('Studio frame limit exceeded')
                    stages = infer(frame, compare_agreement=mirror_agreement, include_selected=candidate_counts)
                    joints = stages[-1]
                    canvas = Image.new('RGB', (width, height), '#172235')
                    count = render(canvas, fit_joints(joints, frame.size, canvas.size), steady=True, layout=[])
                    row = dict(key=video.stem, i=len(rows), after=count)
                    if candidate_counts:
                        row['candidates'] = len(stages[1])
                    rows.append(row)
                    writer.stdin.write(canvas.tobytes())
            finally:
                reader.stdout.close()
                writer.stdin.close()
        if reader.returncode or writer.returncode or not rows:
            raise ValueError('Could not decode or encode the complete video')
        package_review(video, rows, width, height, fps=fps)
        report = video.with_suffix('.pose.json')
        if report.stat().st_size > 32 * 1024**2:
            raise ValueError('Review exceeds the Studio file limit of 32 MiB')
        report.replace(output)
    return len(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'runtime', 'output'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--mirror-agreement', action='store_true',
                        help='Include experimental poses supported by corresponding mirrored joints')
    parser.add_argument('--candidate-counts', action='store_true',
                        help='Include the number of proposed poses before verification per frame')
    args = parser.parse_args()
    print(process(args.source, args.runtime, args.output, mirror_agreement=args.mirror_agreement,
                  candidate_counts=args.candidate_counts), 'frames')
