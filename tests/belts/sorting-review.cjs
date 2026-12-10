// Render the fixed recording's manual boxes and actual Studio masks separately.
// All match decisions use the detection boxes. No polygon labels exist here.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {parcelMasks,cartonFaces}=require('./cluster-model.cjs');
const [split,report,out]=process.argv.slice(2);
const holdout=process.argv.includes('--holdout');
const ref=holdout?require('./sorting-holdout.json'):require('./sorting-reference.json');
const file=path.basename(ref.source);
const names=JSON.parse(fs.readFileSync(path.join(split,'names.json')));
const {frames,summary}=JSON.parse(fs.readFileSync(report));
const rgb=fs.readFileSync(path.join(split,'test.rgb')),size=304*304*3;
assert.equal(rgb.length,frames.length*size);
assert.equal(frames.length,Object.keys(ref.frames).length);
let matches=0,labels=0,predictions=0;
const data=frames.map((r,i)=>{
 const id=Object.keys(ref.frames)[i],gt=ref.frames[id];
 assert.equal(r.image,file+'#'+id);
 assert.equal(names[i],r.image);
 assert.equal(gt.length,r.expected);
 assert.equal(gt.length,r.detected.length);
 assert.equal(r.matched,r.detected.filter(Boolean).length);
 assert.equal(r.matched,r.boxes.filter(b=>b[4]).length);
 labels+=gt.length;matches+=r.matched;predictions+=r.boxes.length;
 const raw=rgb.subarray(i*size,(i+1)*size);
 const boxes=r.boxes.map(([x,y,w,h,hit])=>({x,y,w,h,hit}));
 const raster=parcelMasks(raw,304,304,boxes,3);
 const runs=[];
 for(let k=0;k<raster.length;k++){
  if(!raster[k])continue;
  if(k&&raster[k]===raster[k-1])runs[runs.length-1]++;
  else runs.push(k,raster[k],1);
 }
 boxes.forEach((b,j)=>b.faces=cartonFaces(raw,304,304,b,3,raster,j+1));
 return {id,gt,boxes,detected:r.detected,runs,rgb:raw.toString('base64')};
});
assert.deepEqual([matches,labels,predictions],[summary.matched,summary.expected,summary.predicted]);
const template=fs.readFileSync(path.join(__dirname,'sorting-review.tpl'),'utf8');
const draw=fs.readFileSync(path.join(__dirname,'../../warehouse/parcel-callouts.js'),'utf8');
fs.writeFileSync(out,template.replace('CLIP_NAME',file.slice(0,-4).toUpperCase())
 .replace('/*RASTER*/',JSON.stringify(ref.raster))
 .replace('/*DRAW*/',()=>draw)
 .replace('/*DATA*/',()=>JSON.stringify(data).replaceAll('<','\\u003c'))
 .replace('MATCHES',matches).replace('MISSES',labels-matches).replace('EXTRA',predictions-matches));
