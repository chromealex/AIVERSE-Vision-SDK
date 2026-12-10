"""Decode the licensed samples into temporary RGB fixtures (not committed)."""
from pathlib import Path
import subprocess as sp
import sys
source,out=map(Path,sys.argv[1:3])
out.mkdir(parents=True,exist_ok=True)
for f in sorted(source.rglob('*')):
    if f.suffix not in ['.webm','.ogv']:continue
    width,height=map(int,sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',f]).split(b','))
    scale=min(360/width,304/height)
    w,h=(2*int(v*scale/2) for v in (width,height))
    n=12 if f.stem in ('SLAM','SICK','Fanuc','SLAM-2','Fanuc-2') else 4
    duration=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]))
    for suffix,count,shift in [('',n,0),('-review',4,.035),('-audit',4,-.055)]:
        cmd=['ffmpeg','-y','-v','error','-i',f,'-vf',f'setpts=PTS+{duration*shift}/TB,fps={count}/{duration}:start_time=0,scale={w}:{h}','-frames:v',str(count),'-f','rawvideo','-pix_fmt','rgb24',out/(f.stem+suffix+'.rgb')]
        sp.run(cmd,check=True)
