const test=require('node:test'),assert=require('node:assert/strict');
const {score}=require('./belts/parcel-passes.cjs');
test('A duplicate cannot compensate for a missed crossing, even with equal totals',()=>{
  const first={frame:4,left:true},duplicate={frame:5,left:true};
  assert.deepEqual(score([[2,5],[8,11]],[first,duplicate]),{matched:1,missed:[[8,11]],extra:[duplicate]});
  assert.equal(score([[2,5]],[{frame:4,left:false}]).matched,0);
  assert.throws(()=>score([[1,4],[4,6]],[]));
});
