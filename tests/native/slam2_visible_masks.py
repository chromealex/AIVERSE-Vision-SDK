"""Measure recall on preselected cartons in four full frames of the SLAM-2 conveyor."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def evaluate(video, binary):
    here = Path(__file__).resolve().parent
    labels = json.loads((here.parent/'belts/slam2-visible-reference.json').read_text())
    rows = labels['frames']
    select = '+'.join(f"eq(n,{r['index']})" for r in rows)
    raster = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', video, '-map', '0:v:0',
                                      '-vf', f"select='{select}',scale=304:304", '-frames:v', str(len(rows)),
                                      '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
    if hashlib.sha256(raster).hexdigest() != labels['rgbSha256']:
        raise ValueError('Decoded source pixels differ from the annotated frames')
    replay = subprocess.check_output([binary.resolve(), '--printed-cartons'], input=raster)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder/'polygons.json').write_text(json.dumps([r['polygons'] for r in rows]))
        (folder/'replay').write_bytes(replay)
        score = json.loads(subprocess.check_output(['node', here/'score_parcels.cjs', folder, folder/'replay', '--coverage']))
    return dict(frames=score['frames'], labelled=score['expected'], matched=score['matched'],
                fullFramePredictions=score['predicted'], coverage=score['coverage'], precision=None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('binary', type=Path)
    print(json.dumps(evaluate(**vars(parser.parse_args()))))
