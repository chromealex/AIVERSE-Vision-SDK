"""Read presentation times for the local Studio analysis format."""
import json
import subprocess


def timeline(source):
    args = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_frames',
            '-show_entries', 'frame=best_effort_timestamp_time', '-of', 'json', str(source)]
    frames = json.loads(subprocess.check_output(args))['frames']
    times = [float(f['best_effort_timestamp_time']) for f in frames]
    if not times:
        raise ValueError('No video frames')
    pts = [round((t - times[0]) * 1000000) for t in times]
    if any(a >= b for a, b in zip(pts, pts[1:])):
        raise ValueError('Video timestamps must increase')
    return pts
