"""Measure wall time on consecutive decoded frames with identical detector output."""
import argparse,json,subprocess,time
from pathlib import Path
from PIL import Image
import numpy as np

def measure(runner,sequence):
    times=[];result=[]
    for frame,boxes in sequence:
        start=time.perf_counter()
        out=runner.predict(frame,boxes)
        times.append(time.perf_counter()-start)
        assert len(out)==len(boxes)
        result.append(out)
    info={'frames':len(times),'objects':sum(map(len,result)),'fps':round(len(times)/sum(times),2),
          'p50_ms':round(float(np.median(times))*1000,2),'p95_ms':round(float(np.percentile(times,95))*1000,2),
          'largest_ms':round(max(times)*1000,2)}
    for key in ('model','color'):
        info[key+'_accepted']=sum(o[key]['label']!='Unknown' for row in result for o in row)
        info[key+'_scored']=sum(o[key]['score'] is not None for row in result for o in row)
    return info,result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('video');ap.add_argument('detections');ap.add_argument('--frames',type=int,default=120)
    ap.add_argument('--start',type=int,default=300)
    args=ap.parse_args()
    meta=json.loads(Path(args.detections).read_text())
    w,h=meta['width'],meta['height']
    stop=args.start+args.frames
    if not (0<=args.start<stop<=len(meta['frames'])):raise ValueError('clip range')
    frames=[]
    with subprocess.Popen(['ffmpeg','-v','error','-i',args.video,'-vf',f"fps={meta['fps']},scale={w}:{h},trim=start_frame={args.start}:end_frame={stop},setpts=PTS-STARTPTS",'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE) as proc:
        for i in range(args.start,stop):
            frames.append((Image.frombytes('RGB',(w,h),proc.stdout.read(w*h*3)),meta['frames'][i]))
        assert not proc.stdout.read() and proc.wait()==0
    from classify import VehicleAttributes
    from fast import FastAttributes
    for name,loader in [('baseline',VehicleAttributes),('optimized',FastAttributes)]:
        runner=loader('.')
        cold,_=measure(runner,frames[:8])
        summary,rows=measure(runner,frames)
        print(name,summary,flush=True)
        Path(Path(args.video).stem+'-'+name+'-video.json').write_text(json.dumps(dict(summary=summary,first_eight=cold,frames=rows)))
        del runner
