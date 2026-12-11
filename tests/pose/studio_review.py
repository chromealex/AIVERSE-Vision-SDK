"""Portable, local-only playback of a verified, already rendered pose clip."""
import base64
import hashlib
import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

MAX_FRAMES = 10_000
MAX_REVIEW_BYTES = 32 * 1024**2


def verify_video_timing(video, count, width, height, fps):
    """Studio maps the displayed frame time to a zero-based constant-rate index."""
    command = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
               'stream=width,height,time_base,duration_ts:frame=best_effort_timestamp',
               '-of', 'json', str(video.resolve())]
    try:
        info = json.loads(subprocess.check_output(command))
        stream, = info['streams']
        frames = info['frames']
        step = float(Fraction(stream['time_base'])) * fps
        timestamps = [int(frame['best_effort_timestamp']) for frame in frames]
        duration = int(stream['duration_ts']) * step
    except (subprocess.CalledProcessError, KeyError, TypeError, ValueError, ZeroDivisionError) as error:
        raise ValueError('Could not verify the rendered pose video timeline') from error
    if (len(frames) != count or (stream['width'], stream['height']) != (width, height)
            or step <= 0 or abs(duration-count) > .1
            or any(abs(stamp*step-index) > min(.1, step + 1e-8)
                   for index, stamp in enumerate(timestamps))):
        raise ValueError('Video timestamps, dimensions or frame count differ from pose review rows')


def package_review(video, rows, width, height, *, fps=12, processing_fps=None):
    if type(fps) not in (int, float) or not math.isfinite(fps) or fps <= 0:
        raise ValueError('Expected a positive finite frame rate')
    if not video.stem.strip() or any(type(n) is not int or n <= 0 for n in (width, height)):
        raise ValueError('Expected a clip name and positive video dimensions')
    frames = []
    skeleton_modes = set()
    for index, row in enumerate(rows):
        if index >= MAX_FRAMES:
            raise ValueError('Review exceeds the Studio frame limit')
        if row['key'] != video.stem or row['i'] != index:
            raise ValueError('Pose rows must be in presentation order for a single clip')
        mode = row.get('skeleton_only', False)
        if type(mode) is not bool:
            raise ValueError('Invalid skeleton-only flag')
        skeleton_modes.add(mode)
        n = row['after']
        frame = [n]
        if 'reference' in row:
            frame.extend([row['tile_matches'], row['reference']])
        if (any(type(v) is not int or not 0 <= v <= 1000 for v in frame)
                or len(frame) == 3 and frame[1] > min(n, frame[2])):
            raise ValueError('Invalid pose counts')
        frames.append(frame)
    if not frames:
        raise ValueError('Empty review')
    if len(skeleton_modes) != 1:
        raise ValueError('Mixed skeleton-only and source-backed frames')
    if True in skeleton_modes:
        streams = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type', '-of', 'json',
            str(video.resolve())]))['streams']
        if [stream['codec_type'] for stream in streams] != ['video']:
            raise ValueError('Skeleton-only export requires a single video track')
    # Encode only presentation metadata, counts and the rendered clip.
    metadata = dict(format='aiverse-pose-review/1', clip=video.stem, fps=fps,
                    width=width, height=height, frames=frames)
    if processing_fps is not None:
        if type(processing_fps) not in (int, float) or not math.isfinite(processing_fps) or processing_fps <= 0:
            raise ValueError('Expected a positive finite offline processing rate')
        metadata['processingFps'] = processing_fps
    prefix = json.dumps(metadata, separators=(',', ':')).encode('ascii')[:-1] + b',"sha256":"'
    middle, suffix = b'","mp4":"', b'"}\n'
    overhead = len(prefix) + 64 + len(middle) + len(suffix)
    dest = video.with_suffix('.pose.json')
    with video.open('rb') as source:
        size = source.seek(0, 2)
        if not size or overhead + 4*((size+2)//3) > MAX_REVIEW_BYTES:
            raise ValueError('Expected a nonempty video fitting the Studio 32 MiB file limit')
        verify_video_timing(video, len(frames), width, height, fps)
        source.seek(0)
        digest = hashlib.sha256()
        with TemporaryDirectory(dir=dest.parent) as temp:
            tmp = Path(temp) / dest.name
            with tmp.open('wb') as out:
                out.write(prefix + b'0'*64 + middle)
                # Full blocks are multiples of three; only the last block can have padding.
                remaining = size
                while remaining:
                    length = min(3 * 65536, remaining)
                    block = source.read(length)
                    if len(block) != length:
                        raise ValueError('Video changed during export')
                    remaining -= length
                    digest.update(block)
                    out.write(base64.b64encode(block))
                if source.read(1):
                    raise ValueError('Video changed during export')
                out.write(suffix)
                out.seek(len(prefix))
                out.write(digest.hexdigest().encode('ascii'))
            tmp.replace(dest)
