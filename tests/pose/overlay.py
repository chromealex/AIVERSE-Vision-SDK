from PIL import Image, ImageFont, ImageDraw
import numpy as np
import nearby
from math import floor, ceil
links=[(5,6),(5,7),(7,9),(6,8),(8,10),(5,11),(6,12),(11,12),(11,13),(13,15),(12,14),(14,16)]
fonts=[ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',20)]
def center(q):return np.array(list(q[1].values())).mean(axis=0)
def badge_slots(w, h, count):
 # Reserve four columns even when a neighbour disappears. Numbers are local
 # to each frame and no decision depends on an earlier person's location.
 columns=max(4,count)
 width=min(178,(w-24-8*(columns-1))//columns)
 step=(w-24-width)/(columns-1)
 y=round(h*.205) if w<h else h-70
 return [(round(12+step*k),y,width) for k in range(count)]


def layer_bounds(points, layout, w, h):
 # Bound only the supersampled drawing. Recognition still gets the entire frame.
 if not points:
  return 0,0,1,1
 if layout is None:
  return 0,0,w,h
 coords=[xy for pose in points for xy in pose.values()]
 for _,_,x,y in layout:
  coords.extend([(x,y),(x+nearby.WIDTH,y+nearby.HEIGHT)])
 xs,ys=zip(*coords)
 # Keep the existing 3px antialias margin beyond each 4px joint marker.
 return (max(0,floor(min(xs))-9),max(0,floor(min(ys))-9),
         min(w,ceil(max(xs))+10),min(h,ceil(max(ys))+10))


def render(im,points,*,steady=False,layout=None):
 candidates=[(None,p,[(p[i],p[j]) for i,j in links if i in p and j in p]) for p in points]
 poses=candidates if steady else sorted(candidates,key=lambda q:center(q)[0])
 w,h=im.size
 ink='#071827'
 scale=3
 if steady and layout is None:layout=[]
 if layout is not None:
  nearby.place([q[1] for q in poses],w,h,layout)
 ox,oy,right,bottom=layer_bounds(points,layout,w,h)
 canvas=Image.new('RGBA',((right-ox)*scale,(bottom-oy)*scale))
 d=ImageDraw.Draw(canvas)
 def p(t):return tuple(round(i*scale)-origin*scale for i,origin in zip(t,(ox,oy,ox,oy)))
 def line(x,y,c,size):
  d.line((p(x),p(y)),fill=c,width=round(size*scale))
 def dot(x,y,r,c,outline=None):
  d.ellipse(p((x-r,y-r,x+r,y+r)),fill=c,outline=outline,width=3)
 def panel(x,y,r,b,fill,edge=None,corner=9):
  d.rounded_rectangle(p((x,y,r,b)),radius=corner*scale,fill=fill,outline=edge,width=2)
 font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',15*scale)
 n=len(poses)
 width=min(178,(w-24)//max(n,1)-10)
 margin=12
 gap=10
 last=-width
 assert width>=100 or steady
 if layout is not None:width=nearby.WIDTH
 tags=[]
 for k,q in enumerate(poses):
  _,joints,edges=q
  c=('#82caff','#ffd36b','#56efd0')[round(k*2/(n-1)) if n>1 else (0 if center(q)[0]<w/3 else 2 if center(q)[0]>2*w/3 else 1)]
  if steady:
   c=('#82caff','#ffd36b','#56efd0','#82caff')[k%4]
  torso=[joints[j] for j in (5,6,11,12) if j in joints]
  ref=np.mean(torso,axis=0) if torso else center(q)
  bx=min(w-margin-width-(n-1-k)*(width+gap),max(margin,last+width+gap,round(ref[0]-width/2)))
  last=bx
  by=(round(h*.205)+k*32) if w<h else h-70
  anchor=(max(bx+13,min(ref[0],bx+width-13)),by+37 if w<h else by)
  if layout is not None:
   _,_,bx,by=layout[k]
   anchor=nearby.anchor(*ref,bx,by)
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
  d.text(p((x+(56+width)/2,y+18)),(f'Суставы {count}/12' if width>=166 else f'{count}/12'),font=font,fill='white',anchor='mm')
 if tags:
  box=canvas.getbbox()
  box=tuple(v+a*scale for v,a in zip(box,(ox,oy,ox,oy)))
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
