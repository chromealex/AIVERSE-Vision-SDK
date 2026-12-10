const {test}=require('node:test');
const assert=require('node:assert/strict');
const {inspectSilhouette:inspect,beltMonitor}=require('../warehouse/parcel-inspection.js');
function box(offset=0){
  const m=new Uint8Array(40*40);
  for(let y=4;y<36;y++)m.fill(1,y*40+4+offset,y*40+36+offset);
  return m;
}
test('aligned box, one pixel drift and missing corner',()=>{
  const a=box(),b=box();
  assert.equal(inspect(a,a,40,40).status,'within-tolerance');
  assert.equal(inspect(a,box(1),40,40).loss,0);
  for(let i=4;i<16;i++)b.fill(0,i*40+4,i*40+16);
  assert.equal(inspect(a,b,40,40).status,'review');
  assert.ok(inspect(b,a,40,40).gain>.03);
  assert.equal(inspect(a,b,40,40,{occluded:true}).status,'unknown');
});
test('refuse empty or malformed inputs',()=>{
  assert.equal(inspect(box(),new Uint8Array(1600),40,40).status,'unknown');
  assert.throws(()=>inspect(box(),box(),20,40));
  assert.throws(()=>inspect(box(),box().fill(2),40,40));
});
test('one alert for a continuous stop, rearm after motion',()=>{
  const sample=beltMonitor();
  const events=Array.from({length:15},(_,i)=>sample(i*500,true,i===7?-5:0)).filter(Boolean);
  assert.deepEqual(events.map(e=>e.atMs),[2000,6000]);
  assert.throws(()=>sample(7000,true,0));
});
test('empty belt, missing motion or gaps never complete a pause',()=>{
  const sample=beltMonitor();
  for(let i=0;i<12;i++)assert.equal(sample(i*500,i!==4,i===8?null:0),null);
  assert.equal(sample(10000,true,0),null);
});
test('station reports a stop and shape without inventing metric dimensions',()=>{
  const inspectStation=require('../scripts/inspect-parcels.cjs');
  const mask={reference:'1'.repeat(100),observed:'1'.repeat(100),width:10,height:10};
  const result=inspectStation({parcels:[{mask}],motion:Array.from({length:6},(_,i)=>({ms:500*i,occupied:true,speed:0}))});
  assert.equal(result.parcels[0].dimensions.ok,false);
  assert.equal(result.parcels[0].shape.status,'within-tolerance');
  assert.equal(result.events.length,1);
  assert.throws(()=>inspectStation({parcels:[{mask:{...mask,reference:'2'}}]}));
});
