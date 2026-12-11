"""Portable, local-only playback of a verified, already rendered pose clip."""
import base64
import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

MAX_FRAMES = 10_000
MAX_REVIEW_BYTES = 32 * 1024**2


def package_review(video, rows, width, height, *, fps=12):
    if type(fps) not in (int, float) or not math.isfinite(fps) or fps <= 0:
        raise ValueError('Expected a positive finite frame rate')
    if not video.stem.strip() or any(type(n) is not int or n <= 0 for n in (width, height)):
        raise ValueError('Expected a clip name and positive video dimensions')
    frames = []
    for index, row in enumerate(rows):
        if index >= MAX_FRAMES:
            raise ValueError('Review exceeds the Studio frame limit')
        if row['key'] != video.stem or row['i'] != index:
            raise ValueError('Pose rows must be in presentation order for a single clip')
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
    # Encode only presentation metadata, counts and the rendered clip.
    metadata = dict(format='aiverse-pose-review/1', clip=video.stem, fps=fps,
                    width=width, height=height, frames=frames)
    prefix = json.dumps(metadata, separators=(',', ':')).encode('ascii')[:-1] + b',"sha256":"'
    middle, suffix = b'","mp4":"', b'"}\n'
    overhead = len(prefix) + 64 + len(middle) + len(suffix)
    dest = video.with_suffix('.pose.json')
    with video.open('rb') as source:
        size = source.seek(0, 2)
        if not size or overhead + 4*((size+2)//3) > MAX_REVIEW_BYTES:
            raise ValueError('Expected a nonempty video fitting the Studio 32 MiB file limit')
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
