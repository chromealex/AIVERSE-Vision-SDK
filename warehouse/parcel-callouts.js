// Orthographic projection of a display cuboid fitted to the observed extent.
// Pitch and yaw are presentation choices, not calibrated dimensions.
function parcelCuboid(x,y,w,h,viewWidth){
  const yaw=.45+.21*(1-2*(x+w/2)/viewWidth),pitch=.52;
  const c=Math.cos(yaw),s=Math.sin(yaw),p=Math.sin(pitch);
  const depth=Math.min(.32*w/s,.56*h/(p*c));
  const width=(w-depth*s)/c;
  // Limit foreshortening for flat packages while keeping all vertices in the box.
  const skew=Math.min(h*.18,width*s*p),rise=depth*p*c;
  const project=(u,v,z)=>[x+width*c*u+depth*s*v,y+rise*(1-v)+skew*u+(h-rise-skew)*z];
  return [[0,0],[1,0],[1,1],[0,1]].flatMap(([u,v])=>[project(u,v,0),project(u,v,1)]);
}
function placeParcelLabels(items,W,H){
  const gap=12,height=46;
  const placed=[];
  for(const item of [...items].sort((a,b)=>a.cx-b.cx)){
    let best=null,score=Infinity;
    for(const below of [false,true]){
      for(let row=0;row<Math.ceil(H/(height+gap));row++){
        const y=below?item.y+item.h+62+row*58:item.y-108-row*58;
        if(y<10||y+height>H-10)continue;
        const aim=item.cx-item.width/2;
        const options=[aim,...placed.flatMap(l=>[l.x-gap-item.width,l.x+l.width+gap])];
        for(const target of options){
          const x=Math.max(10,Math.min(W-item.width-10,target));
          if(placed.some(l=>x<l.x+l.width+gap&&x+item.width+gap>l.x&&Math.abs(l.y-y)<height+gap))continue;
          const overlaps=items.some(b=>x<b.x+b.w+4&&x+item.width+4>b.x&&y<b.y+b.h+4&&y+height+4>b.y);
          const cost=Math.abs(x-aim)+row*78+Number(below)*45+Number(overlaps)*2000;
          if(cost<score){score=cost;best={x,y,width:item.width,below,item}}
        }
      }
    }
    if(best)placed.push(best);
  }
  return placed;
}
function drawParcelCallouts(ctx,items){
  const {width:W,height:H}=ctx.canvas;
  ctx.save();ctx.lineJoin='round';ctx.lineCap='round';
  function stroke(color,width){ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()}
  function path(points){
    ctx.beginPath();ctx.moveTo(...points[0]);for(const pt of points.slice(1))ctx.lineTo(...pt);
  }
  for(const b of items){
    const {x,y,w,h,color}=b;
    b.cx=x+w/2;
    b.badge=b.id?'№'+String(b.id).padStart(2,'0'):'';
    ctx.font='700 18px system-ui';b.bw=b.badge?Math.ceil(ctx.measureText(b.badge).width)+20:0;
    ctx.font='600 18px system-ui';b.width=Math.ceil(ctx.measureText(b.text).width)+b.bw+(b.done?56:30);
    const v=parcelCuboid(x,y,w,h,W);
    for(const [ids,alpha] of [[[0,2,4,6],'32'],[[0,2,3,1],'12'],[[2,4,5,3],'25']]){
      path(ids.map(i=>v[i]));ctx.closePath();ctx.fillStyle=color+alpha;ctx.fill();
    }
    path([0,6,4,5,3,1,0,2,4].map(i=>v[i]));ctx.moveTo(...v[2]);ctx.lineTo(...v[3]);
    stroke('#03111d88',4);stroke(color,1.8);
    ctx.beginPath();
    for(const [i,j] of [[0,6],[0,1],[0,2],[6,0],[6,4],[4,6],[4,5],[1,0],[1,3],[3,1],[3,5],[3,2],[5,4],[5,3]]){
      const [x,y]=v[i],dx=v[j][0]-x,dy=v[j][1]-y,k=Math.min(.27,12/Math.hypot(dx,dy));
      ctx.moveTo(x,y);ctx.lineTo(x+k*dx,y+k*dy);
    }
    stroke(color,3.8);
    b.top=[b.cx,(v[0][1]+v[4][1])/2];b.bottom=v[3];
  }
  const labels=placeParcelLabels(items,W,H);
  for(const {x,y,width,below,item:b} of labels){
    const [ax,ay]=below?b.bottom:b.top;
    const px=Math.max(x+18,Math.min(x+width-18,ax)),py=below?y:y+46;
    path([[ax,ay],[ax,ay+(below?17:-17)],[px,py+(below?-13:13)],[px,py]]);
    stroke('#06141fd9',4);stroke(b.color,1.8);
    ctx.beginPath();ctx.arc(ax,ay,4.6,0,Math.PI*2);ctx.fillStyle=b.color;ctx.fill();stroke('#071a28',2);
  }
  for(const {x,y,width,item:b} of labels){
    ctx.save();ctx.shadowColor='#02091288';ctx.shadowBlur=10;ctx.shadowOffsetY=3;
    ctx.beginPath();ctx.roundRect(x,y,width,46,12);ctx.fillStyle='#071623f5';ctx.fill();ctx.restore();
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
if(typeof module!=='undefined')module.exports={parcelCuboid,placeParcelLabels};
