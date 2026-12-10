// Short-lived conveyor labels. Keep only the most recent rectangle and the
// side where each parcel first cleared the counting stripe.
function parcelNumbers(){
  let next=1,active=[],total=0,last=null,recent=[];
  function reset(){
    next=1;active=[];total=0;last=null;recent=[];
  }
  function frame(boxes,ms,vertical,line){
    if(ms===last)return recent;
    if(last!==null&&ms<last)reset();
    last=ms;
    active=active.filter(p=>ms-p.ms<=450);
    const pairs=[];
    for(const p of active)for(const b of boxes){
      const a=p.box;
      const dx=Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x);
      const dy=Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y);
      if(dx<=0||dy<=0)continue;
      const overlap=dx*dy/(a.w*a.h+b.w*b.h-dx*dy);
      if(overlap>=.18)pairs.push({p,b,score:overlap/(1+(ms-p.ms)/450)});
    }
    const used=new Set(),matched=new Map();
    for(const {p,b} of pairs.sort((a,b)=>b.score-a.score)){
      if(used.has(p)||matched.has(b))continue;
      used.add(p);matched.set(b,p);
    }
    recent=boxes.map(box=>{
      let p=matched.get(box);
      if(!p){
        p={id:next++,side:0,done:false};
        active.push(p);
      }
      p.ms=ms;p.box=box;
      const length=vertical?box.w:box.h;
      const offset=(vertical?box.x:box.y)+length/2-line;
      const side=Math.abs(offset)>Math.max(2,length*.1)?Math.sign(offset):0;
      if(side){
        if(!p.side)p.side=side;
        else if(p.side!==side&&!p.done){p.done=true;total++}
      }
      return {...box,id:p.id,done:p.done};
    });
    return recent;
  }
  return {frame,reset,get total(){return total}};
}
if(typeof module!=='undefined')module.exports={parcelNumbers};
