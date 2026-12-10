// Shared 304px pixel-centre raster and one-to-one instance evaluation.
const W=304;
function raster(p){
  const pixels=[];
  for(let y=0;y<W;y++){
    const cuts=[];
    for(let i=0,j=p.length-2;i<p.length;j=i,i+=2){
      if((p[i+1]>y+.5)===(p[j+1]>y+.5))continue;
      cuts.push(p[i]+(y+.5-p[i+1])*(p[j]-p[i])/(p[j+1]-p[i+1]));
    }
    cuts.sort((a,b)=>a-b);
    for(let i=0;i<cuts.length;i+=2)
      for(let x=Math.ceil(cuts[i]-.5);x<cuts[i+1]-.5;x++)pixels.push(y*W+x);
  }
  return pixels;
}
function evaluate(ref,items,detected){
  const pairs=[];
  items.forEach((s,i)=>ref.forEach((r,j)=>{
    let n=0;
    for(const k of r)if(s.has(k))n++;
    if(n)pairs.push({i,j,q:n/(s.size+r.length-n)});
  }));
  const used=new Set(),scores=items.map(()=>0);
  for(const {i,j,q} of pairs.sort((a,b)=>b.q-a.q)){
    if(scores[i]||used.has(j))continue;
    scores[i]=q;used.add(j);
    if(detected&&q>=.5)detected[j]=true;
  }
  return scores;
}
module.exports={raster,evaluate};
