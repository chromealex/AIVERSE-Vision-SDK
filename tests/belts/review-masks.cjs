// Validation only. Reuse the shipped Studio mask ownership map and audit matching.
const fs=require('node:fs'), assert=require('node:assert/strict');
const {parcelMasks}=require('./cluster-model.cjs');
const {raster,evaluate}=require('./mask-metrics.cjs');
const data=JSON.parse(fs.readFileSync(0,'utf8'));
const results=data.map(({rgb,polygons,boxes})=>{
  const pixels=Buffer.from(rgb,'base64');
  assert.equal(pixels.length,304*304*3);
  const reference=polygons.map(raster);
  assert(reference.every(r=>r.length),'Annotation has no pixels at model resolution');
  return boxes.map(row=>{
    const rects=row.map(([x,y,w,h])=>({x,y,w,h}));
    const owner=parcelMasks(pixels,304,304,rects,3);
    const masks=row.map(()=>new Set());
    for(let i=0;i<owner.length;i++)if(owner[i])masks[owner[i]-1].add(i);
    const hits=reference.map(()=>false);
    evaluate(reference,masks,hits);
    return hits.flatMap((ok,i)=>ok?[i]:[]);
  });
});
process.stdout.write(JSON.stringify(results));
