// Fit a vertical carton prism to visible kraft or blue packaging. In image
// space, two top edges make a valley and the base has the opposite profile.
// Reject uncertain fits instead of guessing a camera angle or a box depth.
function cartonFaces(rgb,W,H,b,c=4,owner=null,id=0){
  // Preserve the material fit when supported. A segmented silhouette also
  // lets us test neutral packaging for an actual lid fold.
  return fitCarton(rgb,W,H,b,c,null,0)||(owner&&id?fitCarton(rgb,W,H,b,c,owner,id):null);
}
function fitCarton(rgb,W,H,b,c,owner,id){
  const {x,y,w,h}=b;
  if(w<16||h<10||x<=0||x+w>=W||y<=0||y+h>=H)return null;
  const mask=new Uint8Array(w*h),counts=[0,0,0];
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const k=((j+y)*W+x+i)*c,r=rgb[k],g=rgb[k+1],blue=rgb[k+2];
    const m=owner?Number(owner[(j+y)*W+x+i]===id):blue-r>32&&blue>85&&blue>g+15?2:
      r-g>7&&g-blue>4&&g>=55&&r-blue<82?1:0;
    mask[j*w+i]=m;counts[m]++;
  }
  const m=counts[1]>counts[2]?1:2;
  if(counts[m]<.25*w*h)return null;
  const cols=[];
  for(let i=1;i<w-1;i++){
    let top=h,bottom=-1,n=0;
    for(let j=1;j<h-1;j++){
      const k=j*w+i;
      if(mask[k]!==m)continue;
      let hits=0;
      for(let v=-1;v<=1;v++)for(let u=-1;u<=1;u++)hits+=Number(mask[k+v*w+u]===m);
      if(hits>=6){top=Math.min(top,j);bottom=j;n++}
    }
    if(n>=Math.max(3,.23*h))cols.push([i+.5,top,bottom+1]);
  }
  if(cols.length<w*.58)return null;
  const left=cols[0][0]-.5,right=cols[cols.length-1][0]+.5,span=right-left;
  if(cols.length<span*.75)return null;
  const t=new Float64Array(cols.length),z=new Float64Array(cols.length);
  const middle=cols.length>>1;
  let best=null,loss=Infinity;
  // Search the shared vanishing directions of the two faces under weak
  // perspective. For each footprint, robustly estimate roof and base levels.
  for(let j=1;j<=9;j++){
    const d=span*j/10;
    for(const a of [.08,.14,.22,.33,.48,.65])for(const q of [.08,.14,.22,.33,.48,.65]){
      const rise=d*q,skew=(span-d)*a;
      if(rise+skew>h*.78||Math.min(rise,skew)<1)continue;
      for(let k=0;k<cols.length;k++){
        const [i,lo,hi]=cols[k];
        const u=i-left;
        t[k]=lo-Math.max((d-u)*q,(u-d)*a);
        z[k]=hi+Math.max((span-d-u)*a,(u-span+d)*q);
      }
      const top=t.sort()[middle],bottom=z.sort()[middle],height=bottom-top-rise-skew;
      if(height<Math.max(2,h*.14)||top< -1||bottom>h+1)continue;
      let err=0;
      for(let i=0;i<t.length;i++)err+=Math.min(h*.25,Math.abs(t[i]-top))+Math.min(h*.25,Math.abs(z[i]-bottom));
      err/=2*t.length;
      if(err>Math.max(1.2,h*.075))continue;
      // The visible fold between the lid and the front must agree with the
      // silhouette. A flat face without a fold is not evidence of depth.
      let visible=0,samples=0,brighter=0,darker=0;
      for(let i=left+1;i<right-1;i++){
        const j=Math.round(top+Math.min(rise+(i-left)*a,skew+(right-i)*q));
        if(j<1||j>=h-1)continue;
        const k=((y+j)*W+x+i)*c;
        let delta=0;
        for(let ch=0;ch<3;ch++)delta+=Math.abs(rgb[k-W*c+ch]-rgb[k+W*c+ch]);
        const difference=rgb[k-W*c+1]-rgb[k+W*c+1];
        brighter+=Number(difference>16);darker+=Number(difference< -16);
        visible+=Number(delta>48);samples++;
      }
      if(!samples||visible<samples*.43)continue;
      if(owner&&(Math.max(brighter,darker)<samples*.56||err>h*.065))continue;
      const score=err-h*.09*visible/samples;
      if(score<loss){loss=score;best={top,height,d,rise,skew}}
    }
  }
  if(!best)return null;
  const {top,height,d,rise,skew}=best;
  const lid=[[left,top+rise],[right-d,top+rise+skew],[right,top+skew],[left+d,top]];
  return lid.flatMap(([i,j])=>[[x+i,y+j],[x+i,y+j+height]]);
}
// Display state only. The detector, ownership raster and pass counter keep
// their original bounds. Never paint an object absent from the current frame.
function parcelOverlay(){
  const history=new Map();
  let last=-1;
  function reset(){history.clear();last=-1}
  function frame(items,ms,W,states,colors,ox=0){
    if(ms<last)reset();
    const previous=last,first=last<0;last=ms;
    for(const [id,p] of history)if(ms-p.ms>450)history.delete(id);
    return items.map(raw=>{
      const b={...raw},id=b.id;
      let p=history.get(id);
      const x=b.x+b.w/2,y=b.y+b.h/2;
      if(!p)history.set(id,p={since:first?ms-120:ms,zone:Math.min(2,Math.max(0,Math.floor(3*(x-ox)/W))),hits:0});
      const a=p.box;
      if(a&&ms-p.ms<180){
        const dx=x-a.x-a.w/2,dy=y-a.y-a.h/2;
        const motion=Math.hypot(dx,dy)/Math.max(1,Math.min(a.w,a.h));
        const shape=Math.max(Math.abs(b.w/a.w-1),Math.abs(b.h/a.h-1));
        const still=motion<.045&&shape<.13;
        const gain=still?0:Math.min(1,Math.max(.25,motion*5));
        const size=still?0:Math.max(.22,Math.min(1,shape*1.6));
        b.w=a.w+(b.w-a.w)*size;b.h=a.h+(b.h-a.h)*size;
        b.x=a.x+(a.w-b.w)/2+dx*gain;b.y=a.y+(a.h-b.h)/2+dy*gain;
        if(still&&!b.exactMask&&b.contour&&a.contour)b.contour=a.contour;
        if(ms!==p.ms)p.hits=b.faces?Math.min(3,p.hits+1):Math.max(0,p.hits-1);
        if(a.faces&&(p.hits||still&&b.contour)&&motion<.25&&shape<.3){
          b.faces=a.faces.map((v,i)=>v.map((q,j)=>{
            const moved=q+(j?dy:dx)*gain;
            return still||!b.faces?moved:moved+.25*(b.faces[i][j]-moved);
          }));
        }else if(p.hits<3)b.faces=null;
      }else{
        p.hits=b.faces?1:0;b.faces=null;
      }
      const u=3*(b.x+b.w/2-ox)/W;
      if(u<p.zone-.07||u>p.zone+1.07)p.zone=Math.min(2,Math.max(0,Math.floor(u)));
      b.color=colors[p.zone];b.text=states[p.zone];
      p.continuous=p.ms===previous;
      p.ms=ms;p.box=b;
      return {...b,display:p,opacity:Math.min(1,.15+(ms-p.since)/110)};
    });
  }
  return {frame,reset};
}
function placeParcelLabels(items,W,H){
  const gap=12,height=46;
  const placed=[];
  // Follow the package locally. A short dead band absorbs box jitter.
  function fits(x,y,width){
    return !placed.some(l=>x<l.x+l.width+gap&&x+width+gap>l.x&&Math.abs(l.y-y)<height+gap);
  }
  const priority=b=>b.display?.continuous?0:b.display?.slot?1:2;
  for(const item of [...items].sort((a,b)=>priority(a)-priority(b)||a.cx-b.cx)){
    const {width,cx}=item,cy=item.y+item.h/2,old=item.display?.slot;
    let best=null,score=Infinity;
    function offer(left,top,below,penalty){
      const x=Math.max(10,Math.min(W-width-10,left)),y=Math.round(top);
      if(y<10||y+height>H-(item.display?52:10)||!fits(x,y,width))return;
      const overlaps=items.some(b=>x<b.x+b.w+4&&x+width+4>b.x&&y<b.y+b.h+4&&y+height+4>b.y);
      let cost=Math.hypot(x+width/2-cx,y+height/2-cy)+penalty+Number(overlaps)*2000;
      if(old)cost+=Math.min(120,Math.hypot(old.x-x,old.y-y));
      if(cost<score){score=cost;best={x,y,width,below,item}}
    }
    if(old){
      const dx=cx-old.cx,dy=cy-old.cy;
      if(Math.hypot(dx,dy)<120){
        const left=old.x+(Math.abs(dx)<5?0:dx),top=old.y+(Math.abs(dy)<5?0:dy);
        offer(left,top,old.below,-45);
        // Approach a free row gradually when another parcel enters the side margin.
        const near=y=>items.some(b=>b!==item&&left<b.x+b.w+width/2&&left+1.5*width>b.x&&
          y<b.y+b.h+12&&y+height+12>b.y);
        if(near(top)){
          const step=old.below?14:-14;
          for(let offset=step;Math.abs(offset)<=2*(height+gap);offset+=step){
            if(near(top+offset))continue;
            offer(left,top+step,old.below,-82);
            break;
          }
        }
      }
    }
    for(const below of [false,true]){
      for(let row=0;row<Math.ceil(H/(height+gap));row++){
        const y=below?item.y+item.h+30+row*58:item.y-height-30-row*58;
        const aim=cx-width/2;
        for(const target of [aim,aim-width*.55,aim+width*.55,...placed.flatMap(l=>[l.x-gap-width,l.x+l.width+gap])]){
          offer(target,y,below,below?15:0);
        }
      }
    }
    if(best){
      if(item.display){
        const {x,y,below}=best;
        item.display.slot={x,y,width,below,
          cx:old&&x===old.x&&Math.abs(cx-old.cx)<5?old.cx:cx,
          cy:old&&y===old.y&&Math.abs(cy-old.cy)<5?old.cy:cy};
      }
      placed.push(best);
    }
  }
  return placed;
}
function parcelContours(owner,w,h,boxes,ox,oy,sx,sy){
  const paths=boxes.map(()=>new Path2D()),stride=w+1;
  const edges=boxes.map(()=>new Map());
  function edge(id,a,b){
    const map=edges[id-1];
    if(!map.has(a))map.set(a,[]);
    map.get(a).push(b);
  }
  for(let i=0;i<owner.length;i++){
    const id=owner[i];
    if(!id)continue;
    const x=i%w,y=Math.floor(i/w),k=i+y;
    if(!y||owner[i-w]!==id)edge(id,k,k+1);
    if(x===w-1||owner[i+1]!==id)edge(id,k+1,k+1+stride);
    if(y===h-1||owner[i+w]!==id)edge(id,k+1+stride,k+stride);
    if(!x||owner[i-1]!==id)edge(id,k+stride,k);
  }
  edges.forEach((map,id)=>{
    const path=paths[id];
    let visible=false;
    while(map.size){
      const first=map.keys().next().value,points=[];
      let k=first;
      do{
        points.push([ox+(k%stride)*sx,oy+Math.floor(k/stride)*sy]);
        const from=k,next=map.get(k);
        k=next.pop();
        if(!next.length)map.delete(from);
      }while(k!==first);
      if(points.length<6)continue;
      const smooth=points.map(([x,y],j)=>{
        const a=points[(j+points.length-1)%points.length],b=points[(j+1)%points.length];
        return [(a[0]+2*x+b[0])/4,(a[1]+2*y+b[1])/4];
      });
      visible=true;
      path.moveTo(...smooth[0]);
      for(const pt of smooth.slice(1))path.lineTo(...pt);
      path.closePath();
    }
    if(!visible)paths[id]=null;
  });
  return paths;
}
function drawParcelCallouts(ctx,items,labelsOn=true){
  const {width:W,height:H}=ctx.canvas;
  ctx.save();ctx.lineJoin='round';ctx.lineCap='round';
  function stroke(color,width){ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()}
  function path(points){
    ctx.beginPath();ctx.moveTo(...points[0]);for(const pt of points.slice(1))ctx.lineTo(...pt);
  }
  function outline(color,shape){
    for(const [ink,width] of [['#03111da8',3.3],[color,1.8]]){
      ctx.strokeStyle=ink;ctx.lineWidth=width;
      if(shape)ctx.stroke(shape);else ctx.stroke();
    }
  }
  for(const b of items){
    const {x,y,w,h,color}=b;
    b.cx=x+w/2;
    b.badge=b.id?'№'+String(b.id).padStart(2,'0'):'';
    ctx.font='700 18px system-ui';b.bw=b.badge?Math.ceil(ctx.measureText(b.badge).width)+20:0;
    ctx.font='600 18px system-ui';b.width=Math.ceil(ctx.measureText(b.text).width)+b.bw+(b.done?56:30);
    if(b.display)b.width=Math.max(b.width,b.display.width||0,Math.ceil(ctx.measureText('По центру').width)+b.bw+56);
    if(b.display)b.display.width=b.width;
    const v=b.faces;
    if(b.contour&&(!v||b.segment)){
      ctx.fillStyle=color+'20';ctx.fill(b.contour,'evenodd');
    }
    if(!v||(b.segment&&!b.volume)){
      if(b.contour)outline(color,b.contour);
      else{ctx.beginPath();ctx.roundRect(x,y,w,h,4);outline(color)}
      b.top=[b.cx,y+h*.35];b.bottom=[b.cx,y+h*.65];
      continue;
    }
    // The projected silhouette and labels stay fixed when the lid is toggled.
    path([0,6,4,5,3,1,0].map(i=>v[i]));
    if(!b.segment){ctx.fillStyle=color+'20';ctx.fill()}
    if(b.volume!==false){
      ctx.moveTo(...v[0]);ctx.lineTo(...v[2]);ctx.lineTo(...v[4]);
      ctx.moveTo(...v[2]);ctx.lineTo(...v[3]);
    }
    outline(color);
    // The projected lid may be off-centre within the detector rectangle.
    b.top=[(v[0][0]+v[4][0])/2,(v[0][1]+v[4][1])/2];
    b.bottom=[b.top[0],(v[1][1]+v[5][1])/2];
  }
  if(!labelsOn){ctx.restore();return}
  const labels=placeParcelLabels(items,W,H);
  for(const {x,y,width,below,item:b} of labels){
    ctx.globalAlpha=b.opacity??1;
    const [ax,ay]=below?b.bottom:b.top;
    const px=Math.max(x+18,Math.min(x+width-18,ax)),py=below?y:y+46;
    path([[ax,ay],[ax,ay+(below?17:-17)],[px,py+(below?-13:13)],[px,py]]);
    stroke('#06141fc4',3.2);stroke(b.color,1.5);
    ctx.beginPath();ctx.arc(ax,ay,4.6,0,Math.PI*2);ctx.fillStyle=b.color;ctx.fill();stroke('#071a28',2);
  }
  for(const {x,y,width,item:b} of labels){
    ctx.globalAlpha=b.opacity??1;
    ctx.save();ctx.shadowColor='#02091288';ctx.shadowBlur=10;ctx.shadowOffsetY=3;
    ctx.beginPath();ctx.roundRect(x,y,width,46,12);ctx.fillStyle='#071827fa';ctx.fill();ctx.restore();
    stroke(b.color+'a0',1.4);
    ctx.textBaseline='middle';
    if(b.badge){
      ctx.beginPath();ctx.roundRect(x+6,y+6,b.bw,34,8);ctx.fillStyle=b.color;ctx.fill();
      ctx.fillStyle='#071522';ctx.font='700 18px system-ui';ctx.fillText(b.badge,x+16,y+23);
    }
    ctx.font='600 18px system-ui';ctx.fillStyle='#f0f7ff';ctx.fillText(b.text,x+b.bw+15,y+23);
    if(b.done){path([[x+width-28,y+23],[x+width-23,y+28],[x+width-14,y+17]]);stroke('#75f8cf',3)}
  }
  ctx.restore();
}
if(typeof module!=='undefined')module.exports={cartonFaces,placeParcelLabels,parcelOverlay};
