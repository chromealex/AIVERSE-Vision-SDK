const test=require('node:test');
const assert=require('node:assert/strict');
const {compare}=require('./belts/mask-changes.cjs');
const names=['one','two'];
const polygon=x=>[x,0,x+5,0,x+5,5,x,5];
const refs=[[polygon(0),polygon(6)],[polygon(30)]];
const run=x=>Array.from({length:5},(_,i)=>[i*304+x,5]).flat();
function report(a,b) {
  const frames=[a,b].map((xs,i)=>{
    const labels=i?[30]:[0,6];
    return {image:names[i],expected:labels.length,runs:xs.map(run),
      mask:xs.map(x=>Number(labels.includes(x))),detected:labels.map(x=>xs.includes(x))};
  });
  const matched=frames.flatMap(f=>f.detected).filter(Boolean).length,predicted=a.length+b.length;
  return {frames,summary:{mask:{matched,predicted,unmatched:predicted-matched,expected:3}}};
}
test('Swapping one matched neighbour for another fails even with equal totals',()=>{
  const r=compare(names,refs,report([0],[30]),report([6],[30]));
  assert.deepEqual(r.before,r.after);
  assert.equal(r.noRegression,false);
  assert.deepEqual(r.changes[0].lost,[0]);
  assert.deepEqual(r.changes[0].gained,[1]);
  assert.equal(r.groups['small-near'].lost,1);
});
test('Unmatched increases and count errors cannot cancel between frames',()=>{
  const r=compare(names,refs,report([0,6,40],[30]),report([0,6],[30,40]));
  assert.deepEqual(r.before,r.after);
  assert.deepEqual([r.addedUnmatched,r.removedUnmatched,r.countImproved,r.countWorse],[1,1,1,1]);
  assert.equal(r.noRegression,false);
});
test('Pure gains pass and stale per-label results fail validation',()=>{
  const prev=report([0],[]),next=report([0,6],[30]);
  const r=compare(names,refs,prev,next);
  assert.equal(r.noRegression,true);
  assert.equal(r.groups.all.gained,2);
  next.frames[1].detected[0]=false;
  assert.throws(()=>compare(names,refs,prev,next),/Outdated/);
});
test('A mixed mask fails despite keeping its match, counts and label identity',()=>{
  const base=report([0],[30]),next=report([0],[30]);
  const frame=next.frames[0];
  frame.runs[0]=[...run(0),6,5,310,2];
  frame.mask[0]=25/32;
  const r=compare(names,refs,base,next);
  assert.deepEqual(r.before,r.after);
  assert.equal(r.noRegression,false);
  assert.equal(r.addedMixedPairs,1);
  assert.deepEqual(r.changes[0].mixedPairs,[{labels:[0,1],added:1}]);
  assert.equal(compare(names,refs,next,next).noRegression,true);
  assert.equal(compare(names,refs,next,base).noRegression,true);
});
test('Only exclusive reference pixels count toward the inclusive 20 percent threshold',()=>{
  function sample(width) {
    return {frames:[{image:'a',expected:2,runs:[[0,width]],mask:[8/width],detected:[true,false]}],
      summary:{mask:{expected:2,predicted:1,matched:1,unmatched:0}}};
  }
  const first=[0,0,8,0,8,1,0,1];
  for(const left of [6,8]){
    const labels=[[first,[left,0,10,0,10,1,left,1]]];
    const r=compare(['a'],labels,sample(9),sample(10));
    assert.equal(r.addedMixedPairs,1);
  }
  assert.equal(compare(['a'],[[first,[6,0,9,0,9,1,6,1]]],sample(8),sample(10)).addedMixedPairs,0);
});
test('a different false positive on the same frame is a regression at identical counts',()=>{
  const prev=report([0,6,40],[30]),next=report([0,6,80],[30]);
  const r=compare(names,refs,prev,next);
  assert.deepEqual(r.before,r.after);
  assert.equal(r.noRegression,false);
  assert.deepEqual([r.addedUnmatched,r.removedUnmatched,r.countWorse],[1,1,0]);
  assert.deepEqual(r.changes[0].unmatched,{added:[2],removed:[2]});
  assert.equal(r.changes[0].unmatchedDelta,0);
});
test('reordering and a one-pixel shift preserve the same extra masks',()=>{
  const prev=report([0,6,40,60],[30]),next=report([61,40,0,6],[30]);
  assert.equal(compare(names,refs,prev,next).noRegression,true);
  assert.equal(compare(names,refs,prev,report([42,60,0,6],[30])).noRegression,false);
});
test('an empty mask cannot conceal a new spatial error',()=>{
  const prev=report([0,40],[30]),next=report([0,60],[30]);
  prev.frames[0].runs[1]=[];
  assert.equal(compare(names,refs,prev,prev).noRegression,true);
  assert.equal(compare(names,refs,prev,next).noRegression,false);
});
test('one old unmatched mask cannot excuse two new half-sized masks',()=>{
  const prev=report([0,40],[30]),next=report([0,40,45],[30]);
  prev.frames[0].runs[1]=[...run(40),...run(45)];
  const r=compare(names,refs,prev,next);
  assert.equal(r.addedUnmatched,1);
  assert.equal(r.removedUnmatched,0);
  assert.equal(r.noRegression,false);
});
