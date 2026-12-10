const test=require('node:test');
const assert=require('node:assert/strict');
const {forecast,snapshot,counts}=require('../warehouse/forecast');
test('bound forecasts to physical capacity',()=>{
  assert.equal(forecast([0,5,7,10]),10);
  assert.equal(forecast([10,4,3,1]),0);
  assert.throws(()=>forecast([1,2,-1,2]));
});
test('no future counts leak into either prediction',()=>{
  for(const s of counts)for(let t=5;t<s.length;t++){
    const r=snapshot(s,t);
    assert.deepEqual(r,snapshot(s.slice(0,t+1),t));
    assert.equal(r.prior,forecast(s.slice(0,t-1)));
  }
  assert.equal(snapshot(counts[0],7).future,9);
});
