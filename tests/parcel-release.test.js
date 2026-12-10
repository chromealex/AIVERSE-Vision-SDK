const test=require('node:test'),assert=require('node:assert/strict');
const {assess,checks}=require('./belts/parcel-release.cjs');
const frame=(image,expected,...mask)=>({image,expected,mask});
test('A correct count can hide both a missed and a spurious parcel',()=>{
  const m=assess([frame('a',2,.5,.49),frame('b',0)]);
  assert.equal(m.exactCount,1);
  assert.equal(m.missed,1);assert.equal(m.falsePositives,1);
  assert.equal(m.precision,.5);assert.equal(m.recall,.5);
  assert.equal(checks(m).precision,false);
});
test('Missing negatives and spurious masks on empty belts fail the sample check',()=>{
  assert.equal(checks(assess([frame('a',1,1)])).emptyBelts,false);
  assert.equal(checks(assess([frame('b',0,0)])).emptyBelts,false);
  assert.ok(Object.values(checks(assess([frame('a',1,.9),frame('b',0)]))).every(Boolean));
});
test('Invalid scores, duplicate frames and impossible matches are rejected',()=>{
  const a=frame('a',1,1);
  for(const row of [[],[a,a],[frame('a',1,NaN)],[frame('b',1,.8,.7)]])assert.throws(()=>assess(row));
});
