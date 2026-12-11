// Recompute mask and counting metrics from frame data. A familiar benchmark
// can reject a candidate, but cannot establish performance on unseen video.
const fs=require('node:fs'),assert=require('node:assert/strict');
// Negative clips use detector boxes. Every proposal on them is an error,
// including one whose mask would be empty.
function negativeFrames(rows){
  assert.ok(Array.isArray(rows)&&rows.length);
  return rows.map(({image,expected,predicted,boxes})=>{
    assert.equal(expected,0);
    assert.ok(Array.isArray(boxes)&&predicted===boxes.length);
    return {image,expected,mask:boxes.map(()=>0)};
  });
}
function assess(frames){
  assert.ok(Array.isArray(frames)&&frames.length);
  const names=new Set();
  let exactPositive=0,labels=0,predictions=0,matches=0,exact=0,empty=0,error=0,negative=0,falseFrames=0;
  let completePositiveFrames=0;
  for(const {image,expected,mask} of frames){
    assert.ok(typeof image==='string'&&image.length&&!names.has(image));
    names.add(image);
    assert.ok(Number.isSafeInteger(expected)&&expected>=0);
    assert.ok(Array.isArray(mask)&&mask.every(x=>Number.isFinite(x)&&x>=0&&x<=1));
    const hits=mask.filter(x=>x>=.5).length;
    assert.ok(hits<=expected);
    labels+=expected;predictions+=mask.length;matches+=hits;
    error+=Math.abs(expected-mask.length);
    exactPositive+=Number(expected>0&&mask.length===expected);
    exact+=Number(mask.length===expected);
    if(expected>0 && hits===expected && mask.length===expected) completePositiveFrames++;
    empty+=Number(expected>0&&!mask.length);
    negative+=Number(!expected);
    falseFrames+=Number(!expected&&mask.length>0);
  }
  return {frames:frames.length,labels,predictions,matches,falsePositives:predictions-matches,
    missed:labels-matches,precision:predictions?matches/predictions:0,recall:labels?matches/labels:0,
    exactCount:exact/frames.length, completePositiveFrames,
    correctCountWithWrongMasks:exactPositive-completePositiveFrames,
    positiveExactCount:frames.length>negative?exactPositive/(frames.length-negative):0,
    meanAbsoluteError:error/frames.length,empty,negative,falseFrames};
}
function checks(m){
  return {precision:m.precision>=.95,recall:m.recall>=.90,exactCount:m.exactCount>=.90&&m.positiveExactCount>=.90,
    completeMasks:m.frames>m.negative && m.completePositiveFrames >= .90*(m.frames-m.negative),
    emptyBelts:m.negative>0&&m.falseFrames===0};
}
module.exports={assess,checks,negativeFrames};
if(require.main===module){
  const [input,output,controls]=process.argv.slice(2);
  const frames=JSON.parse(fs.readFileSync(input)).frames;
  if(controls)frames.push(...negativeFrames(JSON.parse(fs.readFileSync(controls)).frames));
  const metrics=assess(frames);
  const gates=checks(metrics);
  const report={metrics,gates,passedSampleChecks:Object.values(gates).every(Boolean)};
  if(output)fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
  console.log(report);
  if(!report.passedSampleChecks)process.exitCode=1;
}
