"""Generate offline full-frame parcel proposals for a local video in Studio."""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

from head import np, torch
from dual import DualDetector
from bracket import GapWindow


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


def analyze(source, backbone, refine=True, neighbours=True, geometry=True, equipment=True, appearance=True, retry=False, parcel_weights=None, reduced=False, gaps=False, bridge_single=False, zoom=False):
    start = time.perf_counter()
    pts = timeline(source)
    digest = hashlib.sha256()
    with source.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    torch.set_num_threads(5)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    detector = DualDetector(backbone, device, refine=refine, neighbours=neighbours, geometry=geometry, equipment=equipment, appearance=appearance, retry=retry, parcel_weights=parcel_weights, reduced=reduced, gaps=gaps, zoom=zoom)
    args = ['ffmpeg', '-v', 'error', '-nostdin', '-i', str(source), '-map', '0:v:0',
            '-vf', 'scale=304:304', '-fps_mode', 'passthrough',
            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    frames = []
    window = GapWindow() if bridge_single else None
    size = 304 * 304 * 3
    with torch.inference_mode(), subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        try:
            while raw := proc.stdout.read(8 * size):
                if len(raw) % size:
                    raise ValueError('Incomplete RGB frame')
                rgb = np.frombuffer(raw, np.uint8).reshape(-1, 304, 304, 3).copy()
                batch = torch.from_numpy(rgb).permute(0, 3, 1, 2).contiguous().to(device)
                if len(frames) + len(rgb) > len(pts):
                    raise ValueError('More decoded frames than timestamps')
                for image, row in zip(rgb, detector(batch), strict=True):
                    if window is not None:
                        patched = window.push(image, row, pts[len(frames)])
                        if patched is not None:
                            frames[-1] = patched
                    frames.append(row)
            if proc.wait() or len(frames) != len(pts):
                raise ValueError('Decoder and presentation timestamps disagree')
        finally:
            if proc.poll() is None:
                proc.terminate()
    print(device, len(frames), 'frames, elapsed seconds', round(time.perf_counter()-start, 2))
    return dict(format='parcel-304-v1', sha256=digest.hexdigest(), us=pts, frames=frames)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('--backbone', type=Path, default=Path('dino.safetensors'))
    parser.add_argument('--no-refine', action='store_true', help='Use the 0.5.18 two-scale baseline')
    parser.add_argument('--no-neighbours', action='store_true', help='Use the 0.5.19 refinement without neighbour recovery')
    parser.add_argument('--no-consensus', action='store_true',
                        help='Use the original 0.5.20 neighbour recovery')
    parser.add_argument('--retry-zoom', action='store_true',
                        help='Recheck small neighbouring proposals in selected enlarged crops')
    parser.add_argument('--retry-gaps', action='store_true',
                        help='Check crowded frames for missing neighbours at two orientations')
    parser.add_argument('--retry-reduced', action='store_true',
                        help='Recheck empty frames for large parcels at two reduced scales')
    parser.add_argument('--retry-empty', action='store_true',
                        help='Check empty results at two additional orientations')
    parser.add_argument('--no-appearance', action='store_true',
                        help='Disable recovery based on parcel appearance at both scales')
    parser.add_argument('--no-equipment', action='store_true',
                        help='Replay the previous model without sorting equipment rejection')
    parser.add_argument('--parcel-weights', type=Path, help='Local candidate from review_parcels.py')
    parser.add_argument('--bridge-single', action='store_true',
                        help='Recover one-frame dropouts between two matching stationary parcel images')
    args = parser.parse_args()
    if args.retry_zoom and args.no_refine:
        parser.error('--retry-zoom requires refinement')
    source = args.video.resolve(strict=True)
    output = source.with_suffix(source.suffix + '.parcels.json')
    data = analyze(source, args.backbone, refine=not args.no_refine, neighbours=not args.no_neighbours,
                   geometry=not args.no_consensus, equipment=not args.no_equipment, appearance=not args.no_appearance,
                   bridge_single=args.bridge_single, gaps=args.retry_gaps, zoom=args.retry_zoom, reduced=args.retry_reduced, retry=args.retry_empty, parcel_weights=args.parcel_weights)
    output.write_text(json.dumps(data, separators=(',', ':')) + '\n')
    print(output)
