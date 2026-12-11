"""Portable, local-only playback of a verified, already rendered pose clip."""
import base64
import hashlib
import json
import math


def package_review(video, rows, width, height, *, fps=12):
    if type(fps) not in (int, float) or not math.isfinite(fps) or fps <= 0:
        raise ValueError('Expected a positive finite frame rate')
    frames = []
    counts = []
    for index, row in enumerate(rows):
        if row['key'] != video.stem or row['i'] != index:
            raise ValueError('Pose rows must be in presentation order for a single clip')
        n = row['after']
        frame = [n]
        if 'reference' in row:
            frame.extend([row['tile_matches'], row['reference']])
        if (any(type(v) is not int or v < 0 for v in frame)
                or len(frame) == 3 and frame[1] > min(n, frame[2])):
            raise ValueError('Invalid pose counts')
        if 'candidates' in row:
            candidate_count = row['candidates']
            if type(candidate_count) is not int or not n <= candidate_count <= 1000:
                raise ValueError('Invalid candidate count')
            counts.append(candidate_count)
        frames.append(frame)
    if not frames:
        raise ValueError('Empty review')
    data = video.read_bytes()
    # Do not export source paths, coordinates, model input, or persistent identifiers.
    payload = dict(format='aiverse-pose-review/1', clip=video.stem, fps=fps,
                   width=width, height=height, frames=frames,
                   sha256=hashlib.sha256(data).hexdigest(),
                   mp4=base64.b64encode(data).decode('ascii'))
    if counts:
        if len(counts) != len(frames):
            raise ValueError('Expected one candidate count per frame')
        payload['candidateCounts'] = counts
    video.with_suffix('.pose.json').write_text(json.dumps(payload, separators=(',', ':'))+'\n')
