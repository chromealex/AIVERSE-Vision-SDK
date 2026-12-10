// Use the original test rasters and count report from package-seg.cjs.
const fs=require('node:fs'),path=require('node:path');
const {denseParcelCount}=require('../../warehouse/dense-count.js');
const [dir,baseline,out]=process.argv.slice(2);
const read=file=>JSON.parse(fs.readFileSync(file));
const names=read(path.join(dir,'names.json')),labels=read(path.join(dir,'test.json'));
const old=read(baseline).frames,raw=fs.readFileSync(path.join(dir,'test.rgb')),size=304*304*3;
if(raw.length!==292*size||[labels,names,old].some(arr=>arr.length!==292))throw Error('Incorrect split');
const frames=labels.map((ref,i)=>{
 if(old[i].image!==names[i]||old[i].expected!==ref.length)throw Error('Unaligned counts');
 // Evaluation-only proximity proxy. At least half the labeled boxes have
 // a neighbor within 3 pixels on the 304 px test raster.
 const near=ref.filter(([x,y,w,h],j)=>ref.some(([l,t,a,b],k)=>j!==k&&
   Math.hypot(Math.max(0,x-l-a,l-x-w),Math.max(0,y-t-b,t-y-h))<=3)).length;
 const dense=denseParcelCount(raw.subarray(i*size,(i+1)*size),304,304,3);
 return {image:names[i],expected:ref.length,old:old[i].predicted,dense,close:ref.length>=2&&near*2>=ref.length};
});
function metrics(rows){
 const score=f=>{
  const e=rows.map(r=>Math.abs(f(r)-r.expected));
  return {mae:e.reduce((a,b)=>a+b,0)/e.length,exact:e.filter(v=>!v).length,withinOne:e.filter(v=>v<=1).length};
 };
 return {n:rows.length,old:score(r=>r.old),constant4:score(()=>4),dense:score(r=>r.dense)};
}
const summary={all:metrics(frames),close:metrics(frames.filter(r=>r.close)),eightPlus:metrics(frames.filter(r=>r.expected>=8)),few:metrics(frames.filter(r=>r.expected<4))};
console.log(summary);
fs.writeFileSync(out,JSON.stringify({summary,frames},null,2)+'\n');
