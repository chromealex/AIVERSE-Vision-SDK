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
    active=active.filter(p=>ms-p.ms<=450||ms<=p.until);
    // Retire a stale merged proposal as soon as separate flat faces
    // replace it. Otherwise a single bad frame can count the parent again.
    active=active.filter(({box:a})=>{
      if(a.w<2*a.h||boxes.length<2)return true;
      let left=Infinity,right=-Infinity;
      for(const b of boxes){
        const x=b.x+b.w/2,y=b.y+b.h/2;
        if(b.w*b.h*3>a.w*a.h||b.w<1.6*b.h||x<a.x||x>a.x+a.w||y<a.y||y>a.y+a.h)continue;
        left=Math.min(left,x);right=Math.max(right,x);
      }
      return right-left<a.w*.25;
    });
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
      // A joined silhouette can swallow both carton centres. Keep the
      // previous separate geometry until the detector resolves them.
      // Minimum broad face is 330 cells of 4 x 4 pixels in largeCartons.
      const covers=a=>Math.abs(a.x+a.w/2-box.x-box.w/2)<=box.w*.56&&
        Math.abs(a.y+a.h/2-box.y-box.h/2)<=box.h*.56;
      const hidden=p.box&&p.box.w*p.box.h>=5280&&covers(p.box)&&active.find(q=>q!==p&&Math.abs(q.ms-p.ms)<=60&&!used.has(q)&&
          q.box&&q.box.w*q.box.h>=5280&&covers(q.box)&&box.w*box.h>1.5*p.box.w*p.box.h&&
          (Math.abs(q.box.x-p.box.x+(q.box.w-p.box.w)/2)>.4*(q.box.w+p.box.w)||
           Math.abs(q.box.y-p.box.y+(q.box.h-p.box.h)/2)>.4*(q.box.h+p.box.h)));
      if(hidden){
        // Refresh both labels only on a shared silhouette. Cap at two gaps
        // from the older separate observation even if the join persists.
        p.until=hidden.until=Math.min(ms+450,Math.min(p.ms,hidden.ms)+900);
        return {...box,id:p.id,done:p.done};
      }
      p.ms=ms;p.box=box;p.until=undefined;
      const length=vertical?box.w:box.h;
      const offset=(vertical?box.x:box.y)+length/2-line;
      // Limit the dead band for wide, thin parcels while retaining a two-pixel jitter floor.
      const side=Math.abs(offset)>Math.max(2,Math.min(length,Math.sqrt(box.w*box.h))*.1)?Math.sign(offset):0;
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
