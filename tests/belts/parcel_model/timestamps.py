"""Read presentation times for the local Studio analysis format."""
from decimal import Decimal
import json
import subprocess


def timeline(source):
    args = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_frames',
            '-show_entries', 'frame=best_effort_timestamp_time:format=format_name', '-of', 'json', str(source)]
    probe = json.loads(subprocess.check_output(args))
    times = [int(Decimal(f['best_effort_timestamp_time']) * 1_000_000) for f in probe['frames']]
    if not times:
        raise ValueError('No video frames')
    # MP4 edit lists may deliberately delay the first video sample. Chrome
    # exposes that delay in mediaTime, including for a video-only MP4.
    is_mp4 = 'mp4' in probe['format']['format_name'].split(',')
    origin = min(times[0], 0) if is_mp4 else times[0]
    pts = [t - origin for t in times]
    if any(a >= b for a, b in zip(pts, pts[1:])):
        raise ValueError('Video timestamps must increase')
    return pts
