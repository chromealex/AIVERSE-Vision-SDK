const {test}=require('node:test');
const assert=require('node:assert/strict');
const {summarize}=require('./belts/sorting-metrics.cjs');
const {clips}=require('./belts/sorting-polygons.json');

function empty(){
  const frames=clips.flatMap(c=>Object.entries(c.frames).map(([id,row])=>({
    image:c.file+'#'+id,expected:row.length,runs:[],mask:[],detected:row.map(()=>false)
  })));
  const mask={expected:70,matched:0,predicted:0,unmatched:0};
  return {frames,summary:{mask}};
}
test('sorting report separates an empty prediction from an empty control',()=>{
  const data=summarize({single:empty(),multi:empty(),base:empty(),zoom:empty()});
  assert.equal(data.modes.zoom.metrics.missed,70);
  assert.equal(data.modes.zoom.perClip['file-004.mp4'].labels,37);
  assert.equal(data.modes.zoom.perClip['file-005.mp4'].labels,33);
  assert.equal(data.modes.zoom.gates.emptyBelts,null);
  assert.equal(data.modes.zoom.gates.recall,false);
  assert.equal(data.delta.noRegression,true);
});
test('sorting report rejects duplicate frames, stale labels and fabricated matches',()=>{
  for(const change of [r=>r.frames[1]=r.frames[0],r=>r.frames.reverse(),
    r=>r.frames[0].detected[0]=true,r=>r.summary.mask.matched=70]){
    const single=empty();
    change(single);
    assert.throws(()=>summarize({single,multi:empty(),base:empty(),zoom:empty()}),assert.AssertionError);
  }
});
