// Mask IoU and rectangle IoU against identical rasterized reference polygons.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {beltParcels,parcelMasks,cartonFaces}=require('./cluster-model.cjs');
const [dir,before,out,...flags]=process.argv.slice(2);
assert.ok(flags.every(f=>['--wrist','--groups','--sorting','--replay','--multi-size','--single','--cached','--development','--parcel2d-validation','--parcel2d-test'].includes(f)), 'Unknown mask audit option');
const cached=flags.includes('--cached');
const single=flags.includes('--single');
assert.ok(!(single&&cached),'Single-pass evaluation verifies boxes by running the model');
const multi=flags.includes('--multi-size');
assert.ok(!multi||(!single&&!cached),'Multi-size evaluation runs a separate detector');
const detect=multi?require('./dense-model.cjs').multiSizeParcelBoxes:single?require('./dense-model.cjs').beltParcels:beltParcels;
const read=file=>JSON.parse(fs.readFileSync(file));
const replay=flags.includes('--replay');
const groups=flags.includes('--groups');
const wrist=flags.includes('--wrist');
assert.ok([wrist,replay,groups,flags.includes('--sorting')].filter(Boolean).length<=1,'Choose a single sorting sample');
const sorting=wrist||groups||replay||flags.includes('--sorting');
const live=before==='-' && (single||multi);
const polygons=read(dir+'/polygons.json'),names=read(dir+'/names.json');
const old=live?names.map((image,i)=>({image,expected:polygons[i].length})):read(before).frames;
const raw=fs.readFileSync(dir+'/test.rgb'),W=304,N=W*W;
const development=flags.includes('--development');
const real=flags.filter(f=>f.startsWith('--parcel2d-'));
assert.ok(real.length+Number(development)+Number(sorting)<=1,'Use one split');
const split=real[0]?.slice('--parcel2d-'.length);
assert.equal(old.length,wrist?4:groups?6:replay?8:sorting?16:split?(split==='test'?294:96):development?147:292);
assert.equal(names.length,old.length);
assert.equal(polygons.length,old.length);
assert.equal(new Set(names).size,names.length);
if(sorting){
  const clips=wrist?[require('./wrist-parcels.json')]:(groups?require('./sorting-groups.json'):replay?require('./sorting-replay.json'):require('./sorting-polygons.json')).clips;
  assert.deepEqual(names,clips.flatMap(c=>Object.keys(c.frames).map(i=>c.file+'#'+i)));
  assert.deepEqual(polygons,clips.flatMap(c=>Object.values(c.frames)));
}else if(split){
  assert.ok(names.every(s=>s.startsWith('parcel2d_real/'+split+'/')&&s.endsWith('/00_rgb.png')));
  assert.equal(polygons.flat().length,split==='test'?408:124);
}else assert.ok(names.every(s=>development?
  s.startsWith('images/val/')&&s.includes('_wugu20230215_')&&!s.includes('_count_wugu_'):
  s.startsWith('images/test/')));
assert.equal(raw.length,N*3*old.length);
const {raster,evaluate}=require('./mask-metrics.cjs');
const frames=old.map((f,i)=>{
  assert.equal(names[i],f.image);
  const ref=polygons[i].map(raster);
  assert.equal(f.expected,ref.length);
  const rgb=raw.subarray(i*3*N,(i+1)*3*N);
  const boxes=cached?f.boxes.map(([x,y,w,h])=>({x,y,w,h})):detect(rgb,W,W,3);
  if(!live)assert.deepEqual(boxes.map(b=>[b.x,b.y,b.w,b.h]),f.boxes.map(b=>b.slice(0,4)));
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
if(!split&&!sorting){
  if(single)assert.ok(summary.mask.at75>summary.rectangle.at75);
  assert.ok(summary.mask.matched>summary.rectangle.matched);
  assert.ok(summary.mask.meanIoU>summary.rectangle.meanIoU);
}
