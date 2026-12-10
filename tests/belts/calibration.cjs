// Replay the frozen Package-Seg report. Numeric source IDs define order,
// not timestamps. Keep all augmented siblings of each reviewed image out.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {calibrateParcels}=require('../../warehouse/count-calibration.js');
const [file,out]=process.argv.slice(2);
const groups=new Map();
for(const frame of JSON.parse(fs.readFileSync(file)).frames){
  const [,id,source]=frame.image.match(/\/(\d+)_(zl20230718_\d+)_png/);
  if(!groups.has(source))groups.set(source,new Map());
  const group=groups.get(source);
  if(!group.has(+id))group.set(+id,[]);
  group.get(+id).push(frame);
}
assert.equal(groups.size,3);
const frames=[],reviews=[],results={};
function metrics(items){
  const stats={frames:items.length};
  for(const key of ['raw','median','calibrated']){
    const e=items.map(r=>Math.abs(r[key]-r.expected));
    stats[key]={mae:e.reduce((a,b)=>a+b,0)/items.length,exact:e.filter(v=>!v).length,withinOne:e.filter(v=>v<=1).length};
  }
  return stats;
}
for(const [source,group] of groups){
  const ids=[...group.keys()].sort((a,b)=>a-b);
  const rows=ids.slice(0,6).map((id,i)=>{
    const f=group.get(id).slice().sort((a,b)=>a.image<b.image?-1:1)[0];
    reviews.push(f.image);
    return {source,ms:i*1000,dense:true,actual:f.expected,automatic:f.dense};
  });
  const a=rows.map(r=>r.actual).sort((a,b)=>a-b),median=Math.round((a[2]+a[3])/2);
  for(const id of ids.slice(6))for(const f of group.get(id)){
    const result=calibrateParcels(rows,source,6000,f.dense);
    assert.equal(result.n,6);
    frames.push({image:f.image,source,close:f.close,expected:f.expected,raw:f.dense,median,calibrated:result.value});
  }
  results[source]=metrics(frames.filter(r=>r.source===source));
}
results.all=metrics(frames);
results.close=metrics(frames.filter(r=>r.close));
assert.equal(frames.length,244);
console.log(results);
fs.writeFileSync(out,JSON.stringify({results,reviews,frames},null,2)+'\n');
