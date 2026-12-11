"""Generate a local skeleton-only Studio review from a video with FFmpeg and RTMO."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter

from PIL import Image

from backend import load
from ordered_export import export_frames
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


def process(source, runtime, output, *, mirror_agreement=False, cpu_threads=4, timings=None, overlap_export=False, coreml=False):
    started = perf_counter()
    infer_seconds = render_seconds = write_seconds = 0.
    if not output.name.endswith('.pose.json'):
        raise ValueError('Choose an output filename ending in .pose.json')
    source = source.resolve(strict=True)
    digests = json.loads(Path(__file__).with_name('assets.json').read_text())
    for name in ('rtmo.zip', 'rtm.zip'):
        if hashlib.sha256((runtime / name).read_bytes()).hexdigest() != digests['Runtime/' + name]:
            raise ValueError('Unexpected model archive: ' + name)
    infer = load(runtime, cpu_threads=cpu_threads, coreml=coreml)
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
        processing_start = perf_counter()
        with subprocess.Popen(decode, stdout=subprocess.PIPE) as reader, subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
            def inferred_frames():
                nonlocal infer_seconds
                index = 0
                while data := reader.stdout.read(size):
                    if len(data) != size or index >= MAX_FRAMES:
                        raise ValueError('Incomplete frame or Studio frame limit exceeded')
                    frame = Image.frombytes('RGB', (width, height), data)
                    start = perf_counter()
                    joints = infer(frame, compare_agreement=mirror_agreement)[-1]
                    infer_seconds += perf_counter() - start
                    yield joints
                    index += 1

            def write_pose(joints):
                nonlocal render_seconds, write_seconds
                start = perf_counter()
                canvas = Image.new('RGB', (width, height), '#172235')
                count = render(canvas, joints, steady=True, layout=layout)
                rows.append(dict(key=video.stem, i=len(rows), after=count, skeleton_only=True))
                start_write = perf_counter()
                render_seconds += start_write - start
                writer.stdin.write(canvas.tobytes())
                write_seconds += perf_counter() - start_write

            try:
                export_frames(inferred_frames(), write_pose, overlap_export)
            finally:
                reader.stdout.close()
                writer.stdin.close()
        if reader.returncode or writer.returncode or not rows:
            raise ValueError('Could not decode or encode the complete video')
        processing_fps = len(rows)/(perf_counter()-processing_start) if timings is not None else None
        package_review(video, rows, width, height, fps=fps, processing_fps=processing_fps)
        report = video.with_suffix('.pose.json')
        report.replace(output)
    if timings is not None:
        elapsed = perf_counter() - started
        timings.update(frames=len(rows), provider='coreml' if coreml else 'cpu', cpuThreads=cpu_threads, elapsedSeconds=elapsed,
                       exportFps=len(rows)/elapsed,
                       inferenceSeconds=infer_seconds, renderSeconds=render_seconds,
                       encoderInputSeconds=write_seconds)
    return len(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'runtime', 'output'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--mirror-agreement', action='store_true',
                        help='Include experimental poses supported by corresponding mirrored joints')
    parser.add_argument('--cpu-threads', type=int, default=4,
                        help='Number of CPU threads per ONNX inference session (default: 4)')
    parser.add_argument('--coreml', action='store_true',
                        help='Use Core ML for supported pose detector layers on macOS')
    parser.add_argument('--overlap-export', action='store_true',
                        help='Render and encode the previous skeleton frame during inference')
    parser.add_argument('--timings', action='store_true',
                        help='Print wall-clock export and stage timings as JSON')
    args = parser.parse_args()
    if args.cpu_threads < 1:
        parser.error('CPU thread count must be positive')
    timings = {} if args.timings else None
    count = process(args.source, args.runtime, args.output, mirror_agreement=args.mirror_agreement,
                    cpu_threads=args.cpu_threads, timings=timings, overlap_export=args.overlap_export, coreml=args.coreml)
    if args.timings:
        print(json.dumps(timings))
    else:
        print(count, 'frames')
