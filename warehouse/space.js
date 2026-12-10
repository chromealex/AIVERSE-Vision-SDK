// Axis-aligned rack footprints on a top-down reference. No person or object tracks.
const plan=get('floor'), pen=plan.getContext('2d'), clip=get('clip');
let sourceUrl, anchor, racks=[], zones=[], drawing='rack';
function defaultPlan() {
  racks=Array.from({length:5},(_,i)=>[90,22+i*94,620,34]);
  zones=Array.from({length:4},(_,i)=>[90,56+i*94,620,60]);
}
defaultPlan();
function drawPlan(){
  pen.fillStyle='#192940';pen.fillRect(0,0,800,440);
  if(clip.readyState>=2) pen.drawImage(clip,0,0,800,440);
  pen.lineWidth=2;
  for(const [x,y,w,h] of racks){
    pen.fillStyle='#719bc17a';pen.fillRect(x,y,w,h);
    pen.strokeStyle='#c2d7f0';pen.strokeRect(x,y,w,h);
  }
  zones.forEach(([x,y,w,h],i)=>{
    pen.fillStyle='#47d4bc55';pen.fillRect(x,y,w,h);
    pen.fillStyle='white';pen.font='bold 18px system-ui';pen.fillText('ABCD'[i],x+5,y+20);
  });
  if(anchor){pen.fillStyle='#ffd16a';pen.fillRect(anchor[0]-5,anchor[1]-5,10,10)}
}
function model(){
  const target=get('world');
  target.replaceChildren();
  target.style.transform='rotateX('+get('tilt').value+'deg) rotateZ('+get('turn').value+'deg)';
  function tile(x,y,w,h,c,cls){
    const t=document.createElement('div');
    t.className=cls;
    t.style.cssText='left:'+x/8+'%;top:'+y/4.4+'%;width:'+w/8+'%;height:'+h/4.4+'%;background:'+c;
    target.append(t);return t;
  }
  const m=+get('minute').value;
  zones.forEach(([x,y,w,h],i)=>{
    const {current,future}=snapshot(counts[i],m);
    const lane=tile(x,y,w,h,future>=8?'#96612c':'#186164','zone');
    lane.textContent='ABCD'[i]+'  '+current*10+'% → '+future*10+'%';
  });
  const height=get('height').value+'px';
  racks.forEach(([x,y,w,h])=>{
    const rack=tile(x,y,w,h,'#253951','rack');
    rack.style.setProperty('--height',height);
    for(const dir of ['north','south','east','west','top']){
      const face=document.createElement('i');
      face.className=dir;rack.append(face);
    }
  });
  get('caption').textContent=racks.length+' racks · '+zones.length+' / 4 aisles · now → +2 min';
}
function refreshPlan(){drawPlan();model()}
get('space').onclick=()=>{
  stopClock();
  const open=get('spaceTab').hidden;
  get('spaceTab').hidden=!open;
  get('demo').hidden=open;
  get('space').textContent=open?'Occupancy':'3D layout';
  get('switch').hidden=open;
  if(!open) clip.pause();
  refreshPlan();
};
get('reference').onchange=e=>{
  const file=e.target.files[0];if(!file)return;
  if(sourceUrl)URL.revokeObjectURL(sourceUrl);
  sourceUrl=URL.createObjectURL(file);
  clip.src=sourceUrl;clip.hidden=false;
  clip.onloadeddata=()=>{racks=[];zones=[];anchor=null;refreshPlan()};
  clip.onerror=()=>{get('caption').textContent='Unsupported clip. Choose a browser-playable file.'};
};
clip.onseeked=clip.onpause=drawPlan;
get('freeze').onclick=()=>{clip.pause();drawPlan()};
get('kind').onchange=e=>{drawing=e.target.value;anchor=null;drawPlan()};
plan.onclick=e=>{
  if(!clip.paused)clip.pause();
  const b=plan.getBoundingClientRect();
  const point=[(e.clientX-b.left)*800/b.width,(e.clientY-b.top)*440/b.height];
  if(!anchor){anchor=point;drawPlan();return}
  const [x,y]=anchor, [u,v]=point;
  anchor=null;
  const rect=[Math.min(x,u),Math.min(y,v),Math.abs(u-x),Math.abs(v-y)];
  if(rect[2]>=8&&rect[3]>=8){
    if(drawing==='rack')racks.push(rect);
    else if(zones.length<4)zones.push(rect);
  }
  refreshPlan();
};
get('undo').onclick=()=>{if(anchor)anchor=null;else(drawing==='rack'?racks:zones).pop();refreshPlan()};
get('clear').onclick=()=>{racks=[];zones=[];anchor=null;refreshPlan()};
get('sample').onclick=()=>{
  clip.pause();clip.removeAttribute('src');clip.load();clip.hidden=true;
  if(sourceUrl)URL.revokeObjectURL(sourceUrl);
  sourceUrl=null;get('reference').value='';anchor=null;defaultPlan();refreshPlan();
};
for(const id of ['height','turn','tilt'])get(id).oninput=model;
get('tick').onclick=()=>{if(get('next').disabled)get('minute').value=5;else get('minute').stepUp();render();model()};
