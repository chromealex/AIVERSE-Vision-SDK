"""Compare rendered, anonymous five-clip pose reviews without storing pixel data."""
import re
import subprocess
from readiness import LENGTHS


def frame_hashes(path, key):
    # Use a finer time base than the export rate so a missing or shifted frame
    # cannot be hidden by rounding, duplication or dropping during decoding.
    text = subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-copyts', '-i', str(path),
        '-map', '0:v:0', '-fps_mode', 'passthrough', '-enc_time_base', '1:120000',
        '-pix_fmt', 'rgb24', '-f', 'framehash', '-hash', 'sha256', '-'
    ], text=True)
    size = (854, 480) if key == 'new' else (1280, 720) if key.startswith('dock') else (720, 1280)
    width, height = size
    lines = text.splitlines()
    if '#tb 0: 1/120000' not in lines or f'#dimensions 0: {width}x{height}' not in lines:
        raise ValueError(f'Unexpected video format for {key}')
    hashes = []
    for line in lines:
        if line.startswith('#'):
            continue
        stream, dts, pts, duration, count, digest = map(str.strip, line.split(','))
        if (int(stream) != 0 or int(pts) != len(hashes)*10000 or int(duration) != 10000
                or int(count) != width*height*3 or not re.fullmatch('[a-f0-9]{64}', digest)):
            raise ValueError(f'Invalid rendered frame for {key} at {len(hashes)}')
        hashes.append(digest)
    if len(hashes) != LENGTHS[key]:
        raise ValueError(f'Incomplete video for {key}: {len(hashes)} frames')
    return hashes


def compare_videos(baseline, candidate, original, current):
    clips = {}
    total = 0
    for key in LENGTHS:
        left, right = (frame_hashes(folder / (key+'.mp4'), key) for folder in (baseline, candidate))
        changed, same_count, layout = [], [], []
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            before, after = original[key, i], current[key, i]
            if a != b:
                changed.append(i)
                if before['after'] == after['after']:
                    same_count.append(i)
            if before.get('badges') != after.get('badges'):
                layout.append(i)
        clips[key] = dict(frames=len(left), changedPixelsAt=changed,
                          changedDespiteEqualCount=same_count, changedBadgeRecordsAt=layout)
        total += len(changed)
    return dict(frames=sum(LENGTHS.values()), changedFrames=total, identicalPixels=total == 0,
                clips=clips, note='Zero-based frames. Encoding can propagate differences. '
                'Review changed frames before attributing them to pose errors.')
