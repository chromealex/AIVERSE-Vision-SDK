const test=require('node:test');
const assert=require('node:assert/strict');
const {evaluate,raster}=require('./belts/mask-metrics.cjs');
const {audit}=require('./belts/mask-coverage.cjs');
const {compare}=require('./belts/mask-changes.cjs');

const rect=(x,w)=>[x,0,x+w,0,x+w,1,x,1];
function report(polygons,runs){
  const detected=polygons.map(()=>false);
  const items=runs.map(([x,w])=>new Set(Array.from({length:w},(_,i)=>x+i)));
  const mask=evaluate(polygons.map(raster),items,detected);
  const matched=detected.filter(Boolean).length,expected=polygons.length,predicted=runs.length;
  return {frames:[{image:'a',expected,runs,mask,detected}],
    summary:{mask:{expected,predicted,matched,unmatched:predicted-matched}}};
}
function diff(refs,a,b){
  return compare(['a'],[refs],report(refs,a),report(refs,b));
}

test('A small absorbed parcel fails the gate even when the larger mask remains matched',()=>{
  const refs=[rect(20,3),rect(0,20)];
  const r=diff(refs,[[0,20]],[[0,23]]);
  assert.deepEqual(r.before,r.after);
  assert.equal(r.noRegression,false);
  assert.deepEqual(r.changes[0].mixedPairs,[{labels:[0,1],added:1}]);
  const a=audit(['a'],[refs],report(refs,[[0,23]]));
  assert.deepEqual(a.separation,{absorbedLabels:1,absorbedPairs:1,absorbedMasks:1,fragmentedLabels:0});
  assert.deepEqual(a.frames[0].absorbed,[{index:0,main:1,small:0,pixels:3,area:3}]);
  assert.equal(diff(refs,[[0,23]],[[0,20]]).noRegression,true);
});
test('Half coverage and overlapping reference pixels cannot establish absorption',()=>{
  for(const refs of [[rect(0,20),rect(20,4)],[rect(0,20),rect(18,4)]])
    assert.equal(diff(refs,[[0,20]],[[0,22]]).addedMixedPairs,0);
});
test('Changing the size ratio of an existing merged pair does not add another pair',()=>{
  const refs=[rect(0,20),rect(20,5)];
  for(const [a,b] of [[24,25],[25,24]])assert.equal(diff(refs,[[0,a]],[[0,b]]).noRegression,true);
});
test('A second substantial piece fails even when unmatched totals stay constant',()=>{
  const refs=[rect(0,10)],base=[[0,6],[20,4]],split=[[0,6],[6,4]];
  const r=diff(refs,base,split);
  assert.deepEqual(r.before,r.after);
  assert.equal(r.noRegression,false);
  assert.equal(r.addedFragments,1);
  assert.deepEqual(r.changes[0].fragments,[{label:0,added:1}]);
  assert.equal(diff(refs,split,split.slice().reverse()).noRegression,true);
  for(const piece of [[9,1],[8,4]]){
    const moved=diff(refs,base,[[0,6],piece]);
    assert.equal(moved.addedFragments,0);
    assert.equal(moved.addedUnmatched,1);
    assert.equal(moved.noRegression,false);
  }
  assert.equal(diff(refs,split,[[0,6],[6,2],[8,2]]).addedFragments,1);
});
