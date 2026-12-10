// Compare two local SDK checkouts on the same decoded Package-Seg development frames.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const [dir,baseline]=process.argv.slice(2);
assert.ok(dir&&baseline,'Pass the decoded development directory and a baseline SDK checkout');
const models=[require(path.resolve(baseline,'tests/belts/cluster-model.cjs')),require('./cluster-model.cjs')];
const n=304*304,raw=fs.readFileSync(path.join(dir,'test.rgb')),samples=[[],[]];
assert.equal(raw.length,147*n*3);
const names=JSON.parse(fs.readFileSync(path.join(dir,'names.json')));
assert.equal(names.length,147);
assert.ok(names.every(s=>s.startsWith('images/val/')));
const indices=[...Array.from({length:48},(_,k)=>k*3),94,97,101];
for(const [i,index] of [0,0,...indices].entries()){
  const rgb=raw.subarray(index*n*3,(index+1)*n*3),frame=new Uint8Array(4*n).fill(255);
  for(let k=0;k<n;k++)for(let j=0;j<3;j++)frame[k*4+j]=rgb[k*3+j];
  const outputs=[];
  for(const id of index%2?[1,0]:[0,1]){
    const model=models[id],t=performance.now();
    const boxes=model.beltParcels(frame,304,304,4);
    const mask=model.parcelMasks(frame,304,304,boxes,4);
    if(i>=2)samples[id].push(performance.now()-t);
    outputs.push({boxes,mask});
  }
  assert.deepEqual(outputs[0].boxes,outputs[1].boxes,'Box difference at '+names[index]);
  assert.ok(outputs[0].mask.every((v,k)=>v===outputs[1].mask[k]),'Mask difference at '+names[index]);
}
function stats(x){
  x.sort((a,b)=>a-b);
  return {samples:x.length,medianMs:x[Math.floor(x.length/2)],p95Ms:x[Math.ceil(x.length*.95)-1],
    fps:1000*x.length/x.reduce((a,b)=>a+b)};
}
console.log(JSON.stringify({baseline:stats(samples[0]),current:stats(samples[1])}));
