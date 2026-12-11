from PIL import Image, ImageFont, ImageDraw
import numpy as np
import nearby
from math import floor, ceil
links=[(5,6),(5,7),(7,9),(6,8),(8,10),(5,11),(6,12),(11,12),(11,13),(13,15),(12,14),(14,16)]
fonts=[ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',size) for size in (20,45)]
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


def render(im,points,*,steady=False,layout=None,captions=None,joint_label='Суставы'):
 candidates=[(None,p,[(p[i],p[j]) for i,j in links if i in p and j in p]) for p in points]
 poses=candidates if steady else sorted(candidates,key=lambda q:center(q)[0])
 w,h=im.size
 if steady and layout is None:layout=[]
 ordered=[q[1] for q in poses]
 if captions is not None:
  numbers=captions.assign(ordered)
  poses=[(n,p,edges) for n,(_,p,edges) in zip(numbers,poses,strict=True)]
  if layout is not None:captions.place(ordered,w,h,layout)
 elif layout is not None:
  nearby.place(ordered,w,h,layout)
 groups=disjoint_layers(points,layout,w,h) if steady and len(poses)>1 else []
 if not groups:
  groups=[(layer_bounds(points,layout,w,h),range(len(poses)))]
 layers=[draw_layer(im,poses,steady,layout,bounds,indices,joint_label) for bounds,indices in groups]
 if poses:
  # Preserve the original resampling boundary at the outer edges. Internal
  # edges need extra transparent pixels for the full Lanczos kernel.
  rects=[rect for rect,_ in layers]
  left,top,right,bottom=[op(axis) for op,axis in zip((min,min,max,max),zip(*rects))]
  for (l,t,r,b),paste in layers:
   paste((max(left,l-3),max(top,t-3),min(right,r+3),min(bottom,b+3)))
 return len(poses)


def disjoint_layers(points,layout,w,h):
 # Merge touching drawing bounds, including antialias margins, before compositing.
 groups=[]
 for i,(pose,tag) in enumerate(zip(points,layout,strict=True)):
  a,b,c,d=layer_bounds([pose],[tag],w,h)
  indices=[i]
  j=0
  while j<len(groups):
   (l,t,r,u),members=groups[j]
   if r<a or c<l or u<b or d<t:
    j+=1
    continue
   groups.pop(j)
   indices.extend(members)
   a,b,c,d=min(a,l),min(b,t),max(c,r),max(d,u)
   j=0  # A larger union may now overlap an earlier group.
  groups.append(((a,b,c,d),sorted(indices)))
 return groups


def marker_scale(joints):
 # Keep adjacent shoulders and knees legible on wide shots.
 xs,ys=zip(*joints.values())
 return max(.54,min(1.,max(max(xs)-min(xs),max(ys)-min(ys))/72))


def draw_layer(im,poses,steady,layout,bounds,indices,joint_label):
 w,h=im.size
 ink='#071827'
 scale=3
 ox,oy,right,bottom=bounds
 canvas=Image.new('RGBA',((right-ox)*scale,(bottom-oy)*scale))
 d=ImageDraw.Draw(canvas)
 def p(t):return tuple(round(i*scale)-origin*scale for i,origin in zip(t,(ox,oy,ox,oy)))
 def line(x,y,c,size):
  d.line((p(x),p(y)),fill=c,width=round(size*scale))
 def dot(x,y,r,c,outline=None):
  d.ellipse(p((x-r,y-r,x+r,y+r)),fill=c,outline=outline,width=max(1,round(3*factor)))
 def panel(x,y,r,b,fill,edge=None,corner=9):
  d.rounded_rectangle(p((x,y,r,b)),radius=corner*scale,fill=fill,outline=edge,width=2)
 font=fonts[1]
 n=len(poses)
 width=min(178,(w-24)//max(n,1)-10)
 margin=12
 gap=10
 last=-width
 assert width>=100 or steady
 if layout is not None:width=nearby.WIDTH
 tags=[]
 for k in indices:
  q=poses[k]
  number,joints,edges=q
  factor=marker_scale(joints)
  c=('#82caff','#ffd36b','#56efd0')[round(k*2/(n-1)) if n>1 else (0 if center(q)[0]<w/3 else 2 if center(q)[0]>2*w/3 else 1)]
  if steady:
   c=('#82caff','#ffd36b','#56efd0','#82caff')[k%4]
  if number is not None:
   c=('#82caff','#ffd36b','#56efd0')[(number-1)%3]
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
   for a,b in edges:line(a,b,color,size*factor)
  for x,y in joints.values():dot(x,y,2.9*factor,c,ink)
  dot(*ref,4.0*factor,c,ink)
  tags.append((bx,by,c,number if number is not None else k+1,len(joints)))
 for x,y,c,k,count in tags:
  panel(x,y,x+width,y+37,ink,c)
  panel(x+5,y+5,x+56,y+32,c,corner=6)
  d.text(p((x+30.5,y+18)),f'№{k:02}',font=font,fill=ink,anchor='mm')
  d.text(p((x+(56+width)/2,y+18)),(f'{joint_label} {count}/12' if width>=166 else f'{count}/12'),font=font,fill='white',anchor='mm')
 if tags:
  box=canvas.getbbox()
  box=tuple(v+a*scale for v,a in zip(box,(ox,oy,ox,oy)))
  rect=(max(0,box[0]//scale-3),max(0,box[1]//scale-3),min(w,box[2]//scale+4),min(h,box[3]//scale+4))
  def paste(rect):
   overlay=canvas.crop(p(rect)).resize((rect[2]-rect[0],rect[3]-rect[1]),Image.Resampling.LANCZOS)
   im.paste(overlay,rect[:2],overlay)
  return rect,paste
 else:
  layer=Image.new('RGBA',(w,54))
  label=ImageDraw.Draw(layer)
  label.rounded_rectangle((14,10,279,47),radius=9,fill=ink)
  label.text((27,19),'Нет подтверждённых поз',font=fonts[0],fill='#dfedf6')
  im.paste(layer,(0,0),layer)
