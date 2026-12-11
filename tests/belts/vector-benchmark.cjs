// Compare both backends in one process, alternating order after warm-up.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const names=['dense-count','cluster-weights','cluster-boxes','mask-weights','parcel-masks',
  'dense-parcel-weights','parcel-quality-weights','carton-patch-weights','parcel-quality','dense-parcels'];
const src=names.map(n=>fs.readFileSync(path.join(__dirname,'../../warehouse',n+'.js'),'utf8')).join('\n');
const models=[undefined,WebAssembly].map(wasm=>new Function('module','WebAssembly',src+
  '\nreturn {detect:multiSizeParcelBoxes,masks:parcelMasks,kernel:parcelVectorKernel}')(undefined,wasm));
assert.ok(models[1].kernel(),'SIMD unavailable');
const pixels=304*304,bytes=3*pixels,raw=fs.readFileSync(process.argv[2]);
if(!raw.length||raw.length%bytes)throw Error('Expected 304 x 304 RGB frames');
const count=Math.min(51,raw.length/bytes),timings=[[],[]];
for(let i=-3;i<count;i++){
  const start=Math.floor(Math.max(i,0)*raw.length/bytes/count)*bytes;
  const frame=new Uint8Array(pixels*4).fill(255),results=[];
  for(let j=0;j<pixels;j++)for(let c=0;c<3;c++)frame[4*j+c]=raw[start+3*j+c];
  for(const v of i%2?[1,0]:[0,1]){
    const m=models[v],t=performance.now(),boxes=m.detect(frame,304,304,4);
    const mask=m.masks(frame,304,304,boxes,4);
    if(i>=0)timings[v].push(performance.now()-t);
    results.push({boxes,mask});
  }
  assert.deepEqual(results[0],results[1]);
}
const report=timings.map((rows,i)=>{
  rows.sort((a,b)=>a-b);
  return {backend:i?'simd':'scalar',count,medianMs:rows[Math.floor(count/2)],
    p95Ms:rows[Math.ceil(.95*count)-1],fps:1000*count/rows.reduce((a,b)=>a+b)};
});
console.log(JSON.stringify(report,null,2));
