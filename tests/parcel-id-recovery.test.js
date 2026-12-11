const test=require('node:test');
const assert=require('node:assert/strict');
const {parcelNumbers,parcelAppearance}=require('../warehouse/parcel-numbers.js');

function replay(color,delay,supplyPixels=true){
  const tracker=parcelNumbers(),box={x:4,y:4,w:12,h:12};
  function show(time,value,shift=0){
    const rgba=new Uint8Array(24*24*4).fill(value);
    const sample=supplyPixels?b=>parcelAppearance(rgba,24,24,b):undefined;
    return tracker.frame([{...box,x:box.x+shift}],time,true,18,sample)[0].id;
  }
  for(const time of [0,33,66,100])assert.equal(show(time,85),1);
  tracker.frame([],200,true,18);
  return show(100+delay,color,1);
}
test('A stationary parcel can recover its number at the previous footprint',()=>{
  assert.equal(replay(90,650),1);
  assert.equal(replay(180,650),2);
  assert.equal(replay(85,800),2);
  assert.equal(replay(85,650,false),2);
});
test('Narrow clipped regions cannot supply a reliable appearance',()=>{
  assert.equal(parcelAppearance(new Uint8Array(8*8*4),8,8,{x:7,y:0,w:8,h:4}),null);
});
