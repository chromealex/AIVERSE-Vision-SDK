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
from studio_review import MAX_FRAMES, package_review


def decode_command(source, width, height, fps):
    # Raw RGB frames have no pixel-aspect metadata. Fit the displayed picture
    # to the canvas before discarding that metadata (anamorphic video included).
    fit = (f"scale=w='max(1,round(min({width},{height}*dar)))':"
           f"h='max(1,round(min({height},{width}/dar)))'")
    filters = f'fps={fps},{fit},setsar=1,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2'
    return ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source), '-map', '0:v:0',
            '-vf', filters, '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1']


def process(source, runtime, output, *, mirror_agreement=False, cpu_threads=4):
    if not output.name.endswith('.pose.json'):
        raise ValueError('Choose an output filename ending in .pose.json')
    source = source.resolve(strict=True)
    digests = json.loads(Path(__file__).with_name('assets.json').read_text())
    for name in ('rtmo.zip', 'rtm.zip'):
        if hashlib.sha256((runtime / name).read_bytes()).hexdigest() != digests['Runtime/' + name]:
            raise ValueError('Unexpected model archive: ' + name)
    infer = load(runtime, cpu_threads=cpu_threads)
    width, height, fps = 640, 480, 12
    size = width * height * 3
    decode = decode_command(source, width, height, fps)
    rows = []
    layout = []
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        video = Path(tmp) / (output.name[:-len('.pose.json')] + '.mp4')
        encode = ['ffmpeg', '-nostdin', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                  '-s', '640x480', '-r', str(fps), '-i', 'pipe:0', '-c:v', 'libx264',
                  '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(video)]
        with subprocess.Popen(decode, stdout=subprocess.PIPE) as reader, subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
            try:
                while data := reader.stdout.read(size):
                    if len(data) != size or len(rows) >= MAX_FRAMES:
                        raise ValueError('Incomplete frame or Studio frame limit exceeded')
                    frame = Image.frombytes('RGB', (width, height), data)
                    joints = infer(frame, compare_agreement=mirror_agreement)[-1]
                    canvas = Image.new('RGB', (width, height), '#172235')
                    count = render(canvas, joints, steady=True, layout=layout)
                    rows.append(dict(key=video.stem, i=len(rows), after=count))
                    writer.stdin.write(canvas.tobytes())
            finally:
                reader.stdout.close()
                writer.stdin.close()
        if reader.returncode or writer.returncode or not rows:
            raise ValueError('Could not decode or encode the complete video')
        package_review(video, rows, width, height, fps=fps)
        report = video.with_suffix('.pose.json')
        report.replace(output)
    return len(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'runtime', 'output'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--mirror-agreement', action='store_true',
                        help='Include experimental poses supported by corresponding mirrored joints')
    parser.add_argument('--cpu-threads', type=int, default=4,
                        help='Number of CPU threads per ONNX inference session (default: 4)')
    args = parser.parse_args()
    if args.cpu_threads < 1:
        parser.error('CPU thread count must be positive')
    print(process(args.source, args.runtime, args.output, mirror_agreement=args.mirror_agreement,
                  cpu_threads=args.cpu_threads), 'frames')
