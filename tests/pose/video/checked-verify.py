from pathlib import Path
import numpy as np,subprocess,json
from collections import Counter
import os
os.chdir(Path(__file__).resolve().parent.parent)
data=json.loads(Path('Pose-Checked-Metrics.json').read_text())
for k,v in data.items():
 w,h=(854,480) if k=='new' else ((1280,720) if k.startswith('dock') else (720,1280))
 p=subprocess.Popen(['ffmpeg','-loglevel','error','-i','Pose-Checked-'+k+'.mp4','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
 m=[]
 while raw:=p.stdout.read(w*h*3):
  im=np.frombuffer(raw,'uint8').reshape(h,w,3)
  n=0
  for y in ([round(h*.205)+32*j for j in range(3)] if w<h else [h-70]):
   strip=im[y+7:y+30].astype('int16')
   # Each 51-pixel number badge is followed by 120 px of dark ink.
   dark=(np.abs(strip-[7,24,39])<22).all(axis=2)
   col=dark.mean(axis=0)
   blocks=np.convolve(col,np.ones(103)/103,'valid')
   matches=[]
   for color in ([130,202,255],[255,211,107],[86,239,208]):
    badge=(np.abs(strip-color)<40).all(axis=2).mean(axis=0)
    bc=np.convolve(badge,np.ones(43)/43,'valid')
    good=np.flatnonzero((bc[:len(blocks)-56]>.43)&(blocks[56:]>.44))
    if len(good):matches.append(good[0])
   n+=len(matches)
  m.append(n)
 assert len(m)==v['frames'] and p.wait()==0
 print(k,'decoded',len(m),'overlay histogram',Counter(m),'expected',v['histogram'])
 assert {str(i):j for i,j in Counter(m).items()}==v['histogram']
 for sample in v['samples']:
  assert sample['after']==m[sample['index']]
  assert Path(f"Pair-{k}-{sample['index']}.jpg").stat().st_size>10000
 v['checked_overlay_frames']=len(m)
subprocess.run(['ffmpeg','-loglevel','error','-ss','1.5','-i','Pose-Checked-shop.mp4','-frames:v','1','-y','Pose-Checked-Preview.png'],check=True)
Path('Pose-Checked-Metrics.json').write_text(json.dumps(data,indent=2))
html=Path('Runtime/comparison.tpl').read_text().replace('##METRICS##',json.dumps(data))
Path('Pose-Checked.html').write_text(html)
