// Mask IoU and rectangle IoU against identical rasterized reference polygons.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {beltParcels,parcelMasks,cartonFaces}=require('./cluster-model.cjs');
const [dir,before,out,...flags]=process.argv.slice(2);
assert.ok(flags.every(f=>['--cached','--development','--parcel2d-validation','--parcel2d-test'].includes(f)), 'Unknown mask audit option');
const cached=flags.includes('--cached');
const read=file=>JSON.parse(fs.readFileSync(file));
const old=read(before).frames,polygons=read(dir+'/polygons.json'),names=read(dir+'/names.json');
const raw=fs.readFileSync(dir+'/test.rgb'),W=304,N=W*W;
const development=flags.includes('--development');
const real=flags.filter(f=>f.startsWith('--parcel2d-'));
assert.ok(real.length<=1&&!(real.length&&development),'Use one split');
const split=real[0]?.slice('--parcel2d-'.length);
assert.equal(old.length,split?(split==='test'?294:96):development?147:292);
assert.equal(names.length,old.length);
assert.equal(polygons.length,old.length);
assert.equal(new Set(names).size,names.length);
if(split){
  assert.ok(names.every(s=>s.startsWith('parcel2d_real/'+split+'/')&&s.endsWith('/00_rgb.png')));
  assert.equal(polygons.flat().length,split==='test'?408:124);
}else assert.ok(names.every(s=>development?
  s.startsWith('images/val/')&&s.includes('_wugu20230215_')&&!s.includes('_count_wugu_'):
  s.startsWith('images/test/')));
assert.equal(raw.length,N*3*old.length);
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
const frames=old.map((f,i)=>{
  assert.equal(names[i],f.image);
  const ref=polygons[i].map(raster);
  assert.equal(f.expected,ref.length);
  const rgb=raw.subarray(i*3*N,(i+1)*3*N);
  const boxes=cached?f.boxes.map(([x,y,w,h])=>({x,y,w,h})):beltParcels(rgb,W,W,3);
  assert.deepEqual(boxes.map(b=>[b.x,b.y,b.w,b.h]),f.boxes.map(b=>b.slice(0,4)));
  const owner=parcelMasks(rgb,W,W,boxes,3);
  const masks=boxes.map(()=>new Set()),rects=boxes.map(({x,y,w,h})=>{
    const rect=new Set();
    for(let j=y;j<y+h;j++)for(let k=x;k<x+w;k++)rect.add(j*W+k);
    return rect;
  });
  const runs=boxes.map(()=>[]);
  for(let k=0;k<N;k++){
    const id=owner[k];
    if(!id)continue;
    masks[id-1].add(k);
    const list=runs[id-1];
    if(k%W&&owner[k-1]===id)list[list.length-1]++;
    else list.push(k,1);
  }
  const detected=ref.map(()=>false);
  const mask=evaluate(ref,masks,detected);
  assert.equal(detected.filter(Boolean).length,mask.filter(q=>q>=.5).length);
  return {image:f.image,expected:ref.length,rectangle:evaluate(ref,rects),mask,detected,runs,
    faces:boxes.map((b,j)=>cartonFaces(rgb,W,W,b,3,owner,j+1))};
});
const expected=frames.reduce((n,f)=>n+f.expected,0);
function metric(key){
  const values=frames.flatMap(f=>f[key]),matched=values.filter(x=>x>=.5).length;
  return {expected,predicted:values.length,matched,unmatched:values.length-matched,
    precision:matched/values.length,recall:matched/expected,meanIoU:values.reduce((a,b)=>a+b,0)/values.length,
    at75:values.filter(x=>x>=.75).length};
}
const summary={rectangle:metric('rectangle'),mask:metric('mask'),empty:frames.flatMap(f=>f.runs).filter(r=>!r.length).length,
  faces:frames.flatMap(f=>f.faces).filter(Boolean).length};
console.log(summary);
fs.writeFileSync(out,JSON.stringify({summary,frames})+'\n');
// These two historical Package-Seg regression checks are not assumptions
// about which method performs better on an independent dataset.
if(!split){
  assert.ok(summary.mask.matched>summary.rectangle.matched);
  assert.ok(summary.mask.meanIoU>summary.rectangle.meanIoU);
}
