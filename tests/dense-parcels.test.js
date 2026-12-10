const {test}=require('node:test');
const assert=require('node:assert/strict');
const {beltParcels,denseParcelSelect}=require('./belts/dense-model.cjs');

test('Single-pass detector rejects invalid input and blank RGB/RGBA frames',()=>{
  for(const c of [3,4]){
    const frame=new Uint8Array(304*304*c).fill(117);
    assert.deepEqual(beltParcels(frame,304,304,c),[]);
    assert.throws(()=>beltParcels(frame,304,303,c));
    assert.throws(()=>beltParcels(frame.subarray(1),304,304,c));
  }
});

test('Single-pass suppression keeps touching boxes and strongest centre without reordering input',()=>{
  const a={x:1,y:5,w:23,h:35,score:.8},b={...a,x:24},weak={...a,x:3,score:.4};
  const candidates=[weak,a,b,{...a,x:66,score:-.7}];
  assert.deepEqual(denseParcelSelect(candidates,0),[a,b]);
  assert.equal(candidates[0],weak);
});
