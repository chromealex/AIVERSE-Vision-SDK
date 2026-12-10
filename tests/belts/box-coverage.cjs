// Attribute missed instances without ever passing the labels to the detector.
// node box-coverage.cjs dataset-folder boxes.json mask-audit.json
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {audit}=require('./mask-coverage.cjs');
const {raster,evaluate}=require('./mask-metrics.cjs');
const W=304;
function rectangle(row){
  assert.ok(Array.isArray(row));
  const [x,y,w,h]=row;
  assert.ok([x,y,w,h].every(Number.isInteger)&&x>=0&&y>=0&&w>0&&h>0&&x+w<=W&&y+h<=W,'Invalid rectangle');
  const pixels=new Set();
  for(let j=y;j<y+h;j++)for(let i=x;i<x+w;i++)pixels.add(j*W+i);
  return pixels;
}
function coverage(names,polygons,detections,masks){
  const checked=audit(names,polygons,masks);
  assert.equal(detections.frames.length,names.length);
  const groups={},frames=checked.frames.map(({image,labels},i)=>{
    const source=detections.frames[i],mask=masks.frames[i];
    assert.equal(source.image,image);
    assert.equal(source.expected,labels.length);
    assert.equal(source.boxes.length,mask.runs.length);
    const rects=source.boxes.map(rectangle),refs=polygons[i].map(raster);
    const hits=refs.map(()=>false);
    assert.deepEqual(evaluate(refs,rects,hits),mask.rectangle,'Rectangle scores disagree');
    const covered=new Uint8Array(W*W);
    for(const rect of rects)for(const p of rect)covered[p]=1;
    const cases=labels.map(({outcome,size},j)=>{
      const maskHit=outcome==='matched';
      const stage=outcome==='unscorable'?'unscorable':
        maskHit?(hits[j]?'both':'maskOnly'):
        hits[j]?'boxOnly':!refs[j].some(p=>covered[p])?(outcome==='untouched'?'noBoxOverlap':'maskBeyondBox'):
        outcome==='untouched'?'boxOverlapWithoutMask':'partialMask';
      for(const key of ['all',size]){
        const row=groups[key]??={expected:0,both:0,maskOnly:0,boxOnly:0,noBoxOverlap:0,
          maskBeyondBox:0,boxOverlapWithoutMask:0,partialMask:0,unscorable:0};
        row.expected++;row[stage]++;
      }
      return stage;
    });
    return {image,cases};
  });
  return {groups,frames};
}
if(require.main===module){
  const [folder,boxes,masks]=process.argv.slice(2);
  const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
  console.log(JSON.stringify(coverage(read(path.join(folder,'names.json')),read(path.join(folder,'polygons.json')),
    read(boxes),read(masks))));
}
module.exports={coverage};
