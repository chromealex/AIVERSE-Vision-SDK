"""Offline comparison on five prepared, anonymised recordings only."""
import os,sys,zipfile,hashlib,time,statistics,subprocess,json
from pathlib import Path
from collections import Counter
os.chdir(Path(__file__).resolve().parent)
sys.path.append('libs')
sys.path.append(str(Path(__file__).resolve().parents[1]))
from backend import unmirror_pose
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import onnxruntime as rt
hashes={'shop':'737f47a8fd27732042db42e5f295e48cd41d5fc85749f4b5ed361c328e315ad7','dock-1':'194c9eab4eea03c55ea448eccc14b4b660c70744bce268d17879eb22bb726d07','dock-2':'c0282fa578be4ced02c9c34bc1c21c83235237eef0d379c6ce2bdac0a39a505c','empty':'f717bcfed79d59970e891b165cb8d04edeca5691b61d497a2eff55f47e7a4c43'}
opts=rt.SessionOptions()
opts.intra_op_num_threads=4
sess=rt.InferenceSession(zipfile.ZipFile('rtmo.zip').read('end2end.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
links=[(5,6),(5,7),(7,9),(6,8),(8,10),(5,11),(6,12),(11,12),(11,13),(13,15),(12,14),(14,16)]
fonts=[ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if b else '')+'.ttf',sz) for sz,b in [(20,1),(16,0),(15,1)]]
hashes['new']='756b84b3e3583c356632a9e51029b0f09ed6b2d04a5f1683a26c143de0ff140f'
def estimate(im,mirror=False):
 if mirror:im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
 w,h=im.size
 a=640/max(w,h)
 resized=im.resize((round(w*a),round(h*a)),Image.Resampling.BILINEAR)
 src=np.full((640,640,3),114,dtype=np.float32)
 src[:resized.height,:resized.width]=np.asarray(resized)[:,:,::-1]
 boxes,kps=sess.run(None,{'input':src.transpose(2,0,1)[None]})
 poses=[]
 for box,pts in zip(boxes[0],kps[0]):
  if box[4]<.30:continue
  p={i:(round(x/a),round(y/a)) for i,(x,y,score) in enumerate(pts) if i>=5 and score>=.55 and 0<=x<w*a and 0<=y<h*a}
  edges=[(p[i],p[j]) for i,j in links if i in p and j in p]
  if len(edges)>=3 and len(p)>=4:

   if mirror:
    p=unmirror_pose(p,w)
    edges=[(p[i],p[j]) for i,j in links if i in p and j in p]
   poses.append((float(box[4]),p,edges))
 return poses
def center(q):return np.array(list(q[1].values())).mean(axis=0)
def close(q,r):
 height=max(y for x,y in q[1].values())-min(y for x,y in q[1].values())
 return np.linalg.norm(center(q)-center(r))<max(10,height*.28)

z=zipfile.ZipFile("rtm.zip")
verify=rt.InferenceSession(z.read(next(a for a in z.namelist() if a.endswith('end2end.onnx'))),sess_options=opts,providers=['CPUExecutionProvider'])
mean=np.array([123.675,116.28,103.53],dtype='float32')
std=np.array([58.395,57.12,57.375],dtype='float32')
def supported(im,q):
 if q[0]>=.55:return True
 xy=np.array(list(q[1].values()))
 lo,hi=xy.min(axis=0),xy.max(axis=0)
 span=max((hi[1]-lo[1])*1.55,(hi[0]-lo[0])*1.8)
 left,top=(lo+hi)/2-[.375*span,.56*span]
 step=span/256
 src=im.transform((192,256),Image.Transform.AFFINE,(step,0,left,0,step,top),Image.Resampling.BILINEAR)
 x=((np.asarray(src,dtype=np.float32)-mean)/std).transpose(2,0,1)[None]
 xx,yy=verify.run(None,{verify.get_inputs()[0].name:x})
 confirmed=0
 for j,pt in q[1].items():
  for k in (j,j+1 if j%2 else j-1):
   if min(xx[0,k].max(),yy[0,k].max())<.55:continue
   candidate=np.array([left+np.argmax(xx[0,k])*step*.5,top+np.argmax(yy[0,k])*step*.5])
   if np.linalg.norm(candidate-pt)<span*.1:
    confirmed+=1
    break
 return confirmed>=4

def select(raw,flipped):
 out=[]
 for q in sorted(raw+flipped,key=lambda s:-s[0]):
  other=flipped if any(z is q for z in raw) else raw
  if q[0]<.55 and not any(close(q,z) for z in other):continue
  if any(close(q,z) for z in out):continue
  out.append(q)
 return out
def render(im,candidates):
 poses=sorted(candidates,key=lambda q:center(q)[0])
 w,h=im.size
 ink='#071827'
 scale=3
 canvas=Image.new('RGBA',(w*scale,h*scale))
 d=ImageDraw.Draw(canvas)
 def p(t):return tuple(round(i*scale) for i in t)
 def line(x,y,c,size):
  d.line((p(x),p(y)),fill=c,width=round(size*scale))
 def dot(x,y,r,c,outline=None):
  d.ellipse(p((x-r,y-r,x+r,y+r)),fill=c,outline=outline,width=3)
 def panel(x,y,r,b,fill,edge=None,corner=9):
  d.rounded_rectangle(p((x,y,r,b)),radius=corner*scale,fill=fill,outline=edge,width=2)
 font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',15*scale)
 n=len(poses)
 width=178
 margin=12
 gap=10
 last=-width
 assert n*(width+gap)<=w
 tags=[]
 for k,q in enumerate(poses):
  _,joints,edges=q
  c=('#82caff','#ffd36b','#56efd0')[round(k*2/(n-1)) if n>1 else (0 if center(q)[0]<w/3 else 2 if center(q)[0]>2*w/3 else 1)]
  torso=[joints[j] for j in (5,6,11,12) if j in joints]
  ref=np.mean(torso,axis=0) if torso else center(q)
  bx=min(w-margin-width-(n-1-k)*(width+gap),max(margin,last+width+gap,round(ref[0]-width/2)))
  last=bx
  by=(round(h*.205)+k*32) if w<h else h-70
  anchor=(max(bx+13,min(ref[0],bx+width-13)),by+37 if w<h else by)
  for color,size in [((7,24,39,173),2.6),(c,1.15)]:line(ref,anchor,color,size)
  for color,size in [((7,24,39,195),3.7),(c,1.8)]:
   for a,b in edges:line(a,b,color,size)
  for x,y in joints.values():dot(x,y,2.9,c,ink)
  dot(*ref,4.0,c,ink)
  tags.append((bx,by,c,k,len(joints)))
 for x,y,c,k,count in tags:
  panel(x,y,x+width,y+37,ink,c)
  panel(x+5,y+5,x+56,y+32,c,corner=6)
  d.text(p((x+30.5,y+18)),f'№{k+1:02}',font=font,fill=ink,anchor='mm')
  d.text(p((x+117,y+18)),f'Суставы {count}/12',font=font,fill='white',anchor='mm')
 if tags:
  box=canvas.getbbox()
  rect=(max(0,box[0]//scale-3),max(0,box[1]//scale-3),min(w,box[2]//scale+4),min(h,box[3]//scale+4))
  overlay=canvas.crop(p(rect)).resize((rect[2]-rect[0],rect[3]-rect[1]),Image.Resampling.LANCZOS)
  im.paste(overlay,rect[:2],overlay)
 else:
  layer=Image.new('RGBA',(w,54))
  label=ImageDraw.Draw(layer)
  label.rounded_rectangle((14,10,279,47),radius=9,fill=ink)
  label.text((27,19),'Нет подтверждённых поз',font=fonts[0],fill='#dfedf6')
  im.paste(layer,(0,0),layer)
 return n
refs=json.loads(Path('pose-reference.json').read_text())
def match(poses,boxes):
 remaining=boxes.copy()
 for q in poses:
  x,y=center(q)
  idx=next((i for i,(l,t,r,b) in enumerate(remaining) if l<=x<=r and t<=y<=b),None)
  if idx is not None:remaining.pop(idx)
 return len(boxes)-len(remaining)
def pair(im,after,boxes,key,idx):
 w,h=im.size
 a=im.copy();d=ImageDraw.Draw(a)
 for box in boxes:d.rectangle(box,outline='#ffcf79',width=3)
 comparison=Image.new('RGB',(w*2+8,h+60),'#0a1a21')
 comparison.paste(a,(0,60));comparison.paste(after,(w+8,60))
 d=ImageDraw.Draw(comparison)
 d.text((20,16),f'Ручная проверка   /   минимум {len(boxes)}   ·   кадр {idx}',font=fonts[0],fill='#ffd688')
 d.text((w+28,16),'Автоматическая разметка',font=fonts[0],fill='#76ffd4')
 comparison.save(f'../Pair-{key}-{idx}.jpg',quality=91)
results={}
for key,check in hashes.items():
 f=Path(key+'.mp4')
 if hashlib.sha256(f.read_bytes()).hexdigest()!=check:raise ValueError(f)
 w,h=(854,480) if key=='new' else ((1280,720) if key.startswith('dock') else (720,1280))
 decoder=subprocess.Popen(['ffmpeg','-loglevel','error','-i',str(f),'-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE)
 encoder=subprocess.Popen(['ffmpeg','-loglevel','error','-f','rawvideo','-s',f'{w}x{h}','-pix_fmt','rgb24','-r','12','-i','-','-c:v','libx264','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart','-y','../Pose-Checked-'+key+'.mp4'],stdin=subprocess.PIPE)
 samples=[];baseline=[];durations=[];counts=[];start=time.perf_counter()
 while raw:=decoder.stdout.read(w*h*3):
  im=Image.frombytes('RGB',(w,h),raw)
  t=time.perf_counter()

  raw=estimate(im)
  old=[q for q in raw if q[0]>=.4]
  baseline.append(len(old))
  chosen=[q for q in select(raw,estimate(im,True)) if supported(im,q)]
  after=im.copy()
  count=render(after,chosen)
  durations.append(time.perf_counter()-t)
  i=len(counts)
  if str(i) in refs[key]:
   boxes=refs[key][str(i)]
   samples.append(dict(index=i,manual_minimum=len(boxes),before=len(old),before_matched=match(old,boxes),after=count,after_matched=match(chosen,boxes)))
   pair(im,after,boxes,key,i)
  counts.append(count)
  encoder.stdin.write(after.tobytes())
 encoder.stdin.close()
 if encoder.wait() or decoder.wait():raise RuntimeError('ffmpeg')
 results[key]={'frames':len(counts),'samples':samples,'baseline_hist':dict(Counter(baseline)),'histogram':dict(Counter(counts)),'model_overlay_fps':round(len(counts)/sum(durations),2),'transcode_fps':round(len(counts)/(time.perf_counter()-start),2)}
 print(key,results[key],flush=True)
Path('../Pose-Checked-Metrics.json').write_text(json.dumps(results,indent=2))
