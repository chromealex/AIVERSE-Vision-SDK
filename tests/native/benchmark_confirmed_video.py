"""Time the offline confirmed-mask experiment on a short local conveyor clip."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

from export_parcel_video import LIMIT, SIDE, studio_instances, timeline

from tiled_parcels import combine, tile_frames

HERE = Path(__file__).resolve().parent


def benchmark(source, binary, weights, output):
    if output.resolve() in {p.resolve() for p in (source, binary, weights)}:
        raise ValueError('Choose a separate output file')
    start = perf_counter()
    times = timeline(source)
    with source.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp)
        rgb = folder/'test.rgb'
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', source, '-map', '0:v:0',
                        '-vf', 'scale=304:304', '-fps_mode', 'passthrough', '-f', 'rawvideo',
                        '-pix_fmt', 'rgb24', rgb], check=True)
        if rgb.stat().st_size != len(times)*SIDE*SIDE*3:
            raise ValueError('Decoded frame count differs from the video timeline')
        names = [str(i) for i in range(len(times))]
        (folder/'names.json').write_text(json.dumps(names))
        baseline = []
        with (folder/'base').open('w') as stream, (folder/'native').open('w') as native, \
                (folder/'confirmed').open('w') as confirmed:
            results = tile_frames(binary, rgb, workers=4)
            for name, (original, crops) in zip(names, results, strict=True):
                print(json.dumps(original), file=native)
                witness = combine(original, crops[208], crops[240])
                print(json.dumps(witness), file=confirmed)
                boxes, masks = studio_instances(original)
                baseline.append(boxes)
                print(json.dumps(dict(image=name, runs=masks)), file=stream)
        subprocess.run([sys.executable, HERE.parent/'belts/parcel_instance_masks.py', weights, folder,
                        folder/'model', '--image-size', '640', '--device', 'cpu'], check=True)
        for script, inputs, dest in [
            ('confirmed_model_masks.cjs', [folder/'base', folder/'model', folder/'confirmed'], 'agreed'),
            ('confirmed_frame_masks.cjs', [folder/'native', folder/'agreed', folder, '--stable'], 'stable'),
        ]:
            with (folder/dest).open('w') as stream:
                subprocess.run(['node', HERE/script, *inputs], stdout=stream, check=True)
        masks = []
        additions = 0
        with (folder/'stable').open() as combined:
            for name, boxes, line in zip(names, baseline, combined, strict=True):
                row = json.loads(line)
                if row['image'] != name:
                    raise ValueError('Unexpected frame order')
                runs = row['runs']
                for mask in runs[len(boxes):]:
                    segments = [(offset % SIDE, offset // SIDE, n)
                                for offset, n in zip(mask[::2], mask[1::2], strict=True)]
                    left = min(x for x, y, n in segments)
                    top = min(y for x, y, n in segments)
                    boxes.append([left, top, max(x+n for x,y,n in segments)-left,
                                  max(y for x,y,n in segments)+1-top])
                    additions += 1
                masks.append(runs)
        dest = folder/'review'
        with dest.open('w') as stream:
            json.dump(dict(format='parcel-304-v1', sha256=digest, us=times, frames=baseline,
                           masks=masks), stream, separators=(',', ':'))
        if dest.stat().st_size > LIMIT:
            raise ValueError('Review exceeds the Studio size limit')
        dest.replace(output)
    seconds = perf_counter()-start
    print(json.dumps(dict(frames=len(times), additions=additions, seconds=round(seconds, 3),
                          fps=round(len(times)/seconds, 2))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'binary', 'weights', 'output'):
        parser.add_argument(key, type=Path)
    benchmark(**vars(parser.parse_args()))
