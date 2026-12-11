// Short-lived conveyor labels. Keep only the most recent rectangle and the
// side where each parcel first cleared the counting stripe.
function parcelAppearance(pixels,width,height,box){
  const left=Math.max(0,Math.floor(box.x+box.w*.2));
  const top=Math.max(0,Math.floor(box.y+box.h*.2));
  const right=Math.min(width,Math.ceil(box.x+box.w*.8));
  const bottom=Math.min(height,Math.ceil(box.y+box.h*.8));
  if(right-left<3||bottom-top<3)return null;
  const cut=(length,cell)=>Math.floor(length/3)*cell+Math.min(length%3,cell);
  const signature=[];
  for(let row=0;row<3;row++)for(let col=0;col<3;col++){
    const channels=[[],[],[]];
    for(let y=top+cut(bottom-top,row);y<top+cut(bottom-top,row+1);y++){
      for(let x=left+cut(right-left,col);x<left+cut(right-left,col+1);x++){
        const offset=(y*width+x)*4;
        for(let c=0;c<3;c++)channels[c].push(pixels[offset+c]);
      }
    }
    for(const values of channels){
      values.sort((a,b)=>a-b);
      signature.push((values[Math.floor(values.length/2)]+values[Math.floor((values.length-1)/2)])/2);
    }
  }
  return signature;
}
function sameParcelAppearance(previous,current){
  if(!previous||!current)return false;
  const differences=previous.map((v,i)=>Math.abs(v-current[i])).sort((a,b)=>a-b);
  return differences[Math.floor(differences.length/2)]<=24;
}
function parcelNumbers({crossingTimes=false}={}){
  const observeCrossing = typeof observeLineCrossing === "function"
    ? observeLineCrossing : require("../vision/line-crossing.js").observeLineCrossing;
  let next=1,active=[],total=0,last=null,recent=[];
  function reset(){
    next=1;active=[];total=0;last=null;recent=[];
  }
  function frame(boxes,ms,vertical,line,sample){
    if(ms===last)return recent;
    if(last!==null&&ms<last)reset();
    const previousFrame=last;
    last=ms;
    active=active.filter(p=>ms-p.ms<=450||ms<=p.until||(sample&&p.steady>=3&&ms-p.ms<=750));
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
    const staleCandidates=new Set();
    for(const p of active)for(const b of boxes){
      const a=p.box;
      const dx=Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x);
      const dy=Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y);
      if(dx<=0||dy<=0)continue;
      const overlap=dx*dy/(a.w*a.h+b.w*b.h-dx*dy);
      if(ms-p.ms>450 && !(ms<=p.until)){
        if(overlap<.65||!sameParcelAppearance(p.appearance,sample(a)))continue;
      }
      if(overlap<.18)continue;
      const areaRatio=Math.min(a.w*a.h,b.w*b.h)/Math.max(a.w*a.h,b.w*b.h);
      // A joined silhouette can be several times larger than one carton.
      // Prefer a consecutive observation only when its size is comparable.
      const continuity=p.ms===previousFrame && areaRatio>=.5 ? 1+.5*areaRatio : 1;
      if(ms-p.ms>=200)staleCandidates.add(b);
      pairs.push({p,b,continuity,score:overlap/(1+(ms-p.ms)/450)});
    }
    for(const pair of pairs)if(staleCandidates.has(pair.b))pair.score*=pair.continuity;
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
        return {...box,id:p.id,done:p.done,...p.event};
      }
      const stable=sample && p.box && ms-p.ms<=450 &&
        Math.abs(p.box.x+p.box.w/2-box.x-box.w/2)<=4 &&
        Math.abs(p.box.y+p.box.h/2-box.y-box.h/2)<=4;
      p.steady=stable?(p.steady||0)+1:0;
      p.appearance=p.steady>=3?sample(box):null;
      if (crossingTimes && !p.done && p.side && p.box) {
        const offset = b => (vertical ? b.x+b.w/2 : b.y+b.h/2)-line;
        const before = offset(p.box)*p.side, now = offset(box)*p.side;
        if (p.ms !== previousFrame || now > 0) p.crossingInterval = undefined;
        else if (before > 0 && now <= 0) p.crossingInterval = [p.ms, ms];
      }
      p.ms=ms;p.box=box;p.until=undefined;
      if (observeCrossing(p, box, vertical, line)) {
        total++;
        if (crossingTimes) p.event = {confirmedAtMs:ms, crossedBetweenMs:p.crossingInterval || null};
      }
      return {...box,id:p.id,done:p.done,...p.event};
    });
    return recent;
  }
  return {frame,reset,get total(){return total}};
}
if(typeof module!=='undefined')module.exports={parcelNumbers,parcelAppearance};
