const test=require('node:test'),assert=require('node:assert/strict');
const {assess,checks}=require('./belts/parcel-release.cjs');
const frame=(image,expected,...mask)=>({image,expected,mask});
test('A correct count can hide both a missed and a spurious parcel',()=>{
  const m=assess([frame('a',2,.5,.49),frame('b',0)]);
  assert.equal(m.exactCount,1);
  assert.equal(m.correctCountWithWrongMasks,1);
  assert.equal(m.completePositiveFrames,0);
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
test('Empty controls cannot inflate the positive-frame count gate',()=>{
  const controls=Array.from({length:20},(_,i)=>frame('control'+i,0));
  const metrics=assess([frame('a',2,.9),...controls]);
  assert.ok(metrics.exactCount>.9);
  assert.equal(metrics.positiveExactCount,0);
  assert.equal(checks(metrics).exactCount,false);
});
test('Detector proposals on control clips are counted even without masks',()=>{
  const {negativeFrames}=require('./belts/parcel-release.cjs');
  const row={image:'empty@0.5',expected:0,predicted:2,boxes:[[1,2,3,4],[5,6,7,8]]};
  const m=assess([frame('a',1,.9),...negativeFrames([row])]);
  assert.equal(m.falseFrames,1);
  assert.equal(m.falsePositives,2);
  assert.equal(m.precision,1/3);
  assert.throws(()=>negativeFrames([{...row,expected:1}]));
  assert.throws(()=>negativeFrames([{...row,predicted:0}]));
});
test('Complete parcel frames require one passing mask per label and no extra output',()=>{
  const m=assess([frame('complete',2,.5,.75),frame('extra',1,.9,.1),
    frame('missing',2,.8),frame('empty',0),frame('control-error',0,.1)]);
  assert.equal(m.completePositiveFrames,1);
  assert.equal(m.correctCountWithWrongMasks,0);
});
test('High aggregate precision and correct totals cannot hide substituted parcel masks',()=>{
  const masks=Array(20).fill(.8);
  const good=i=>frame('good'+i,20,...masks);
  const wrong=i=>frame('wrong'+i,20,...masks.slice(1),.2);
  const control=frame('empty',0);
  const rows=Array.from({length:8},(_,i)=>good(i));
  const result=checks(assess([...rows,wrong(0),wrong(1),control]));
  assert.ok(result.precision && result.recall && result.exactCount && result.emptyBelts);
  assert.equal(result.completeMasks,false);
  assert.equal(checks(assess([...rows,good(8),wrong(0),control])).completeMasks,true);
  assert.equal(checks(assess([control])).completeMasks,false);
});
