"""Measure full-frame parcel mask recall as input scale and aspect ratio change."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'belts'))
from parcel_instance_masks import encode_instances, load_model


def evaluate(source, weights, confidence):
    if not 0 < confidence <= 1:
        raise ValueError('Expected a confidence cutoff in (0, 1]')
    with source.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest == '688d4ad4f24240153d1b75089f1fbf5480135347472e827ff40b0289e25bf948':
        rows = json.loads((HERE.parent/'belts/slam2-visible-reference.json').read_text())['frames']
    elif digest == '8e5aaaa96b5bab2abf6de7a5da40412f8dcfb3432afca58d87eab21763ece8e9':
        rows = [dict(index=i, polygons=[]) for i in [5,35,65,95]]
    else:
        raise ValueError('Expected the original SLAM-2 recording or the pinned empty conveyor')
    info = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                                    'stream=width,height','-of','json',source])
    video, = json.loads(info)['streams']
    w,h = video['width'],video['height']
    indices = '+'.join(f"eq(n,{r['index']})" for r in rows)
    raw = subprocess.check_output(['ffmpeg','-v','error','-i',source,'-map','0:v:0','-vf',f"select='{indices}'",
                                   '-frames:v',str(len(rows)),'-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','-'])
    frames = np.frombuffer(raw,np.uint8).reshape(len(rows),h,w,3)
    model = load_model(weights)
    modes = [(304,304,640),(304,round(304*h/w),640),(w,h,640),(w,h,1280)]
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        (folder/'polygons.json').write_text(json.dumps([r['polygons'] for r in rows]))
        for width,height,size in modes:
            with (folder/'replay').open('w') as stream:
                for frame in frames:
                    image = cv2.resize(frame,(width,height),interpolation=cv2.INTER_AREA)
                    result, = model.predict(image, imgsz=size, conf=confidence, retina_masks=True, device='cpu', verbose=False)
                    runs = []
                    if result.masks is not None:
                        masks = result.masks.data.cpu().numpy()
                        if masks.shape != (len(result.boxes),height,width):
                            raise ValueError('Prediction raster differs from decoded input')
                        scaled = np.stack([cv2.resize(m,(304,304),interpolation=cv2.INTER_AREA)>=.5
                                           for m in masks.astype(np.float32)])
                        runs = encode_instances(scaled,result.boxes.conf.cpu().numpy())
                    native = sorted([s,n,j] for j,instance in enumerate(runs,1)
                                    for s,n in zip(instance[::2],instance[1::2]))
                    # The mask scorer uses only the length of the instance list.
                    print(json.dumps(dict(objects=[None]*len(runs),maskRuns=native)),file=stream)
            report = json.loads(subprocess.check_output(['node',HERE/'score_parcels.cjs',folder,folder/'replay','--coverage']))
            print(json.dumps(dict(source=[width,height],network=size,confidence=confidence,frames=report['frames'],
                                  labelled=report['expected'],matched=report['matched'],predictions=report['predicted'],
                                  coverage=report['coverage'])),
                  flush=True)


def score_empty_replay(folder, weights, confidence):
    names = json.loads((folder/'names.json').read_text())
    polygons = json.loads((folder/'polygons.json').read_text())
    if not names or len(set(names)) != len(names) or len(names) != len(polygons) or any(polygons):
        raise ValueError('Expected distinct parcel-free control frames')
    if not 0 < confidence <= 1:
        raise ValueError('Expected a confidence cutoff in (0, 1]')
    frames = np.memmap(folder/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),304,304,3)
    model = load_model(weights)
    clips = {}
    for i in range(0,len(names),8):
        batch = [np.ascontiguousarray(im[...,::-1]) for im in frames[i:i+8]]
        results = model.predict(batch, imgsz=640, conf=confidence, device='cpu', verbose=False)
        for name, result in zip(names[i:i+8],results,strict=True):
            clip, _, timestamp = name.rpartition('@')
            if not clip or not timestamp:
                raise ValueError('Expected clip@time control names')
            row = clips.setdefault(clip, dict(frames=0, falseFrames=0, predictions=0))
            count = len(result.boxes)
            row['frames'] += 1
            row['falseFrames'] += int(count > 0)
            row['predictions'] += count
    return clips


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('weights',type=Path)
    parser.add_argument('--confidence',type=float,default=.25)
    parser.add_argument('--empty-replay',action='store_true',
                        help='Score all frames in a prepared parcel-free directory, grouped by source clip')
    args = parser.parse_args()
    if args.empty_replay:
        print(json.dumps(score_empty_replay(args.source,args.weights,args.confidence)))
    else:
        evaluate(args.source,args.weights,args.confidence)
