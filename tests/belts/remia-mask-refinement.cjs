// Experimental box-to-mask refinement. Inputs contain pixels and predictions only.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {multiSizeParcelBoxes, parcelMasks, restoreCartonPatches} = require('./dense-model.cjs');
const [dataset, proposalsPath, output, nativePath] = process.argv.slice(2);
const side = 304, area = side * side;
const names = JSON.parse(fs.readFileSync(path.join(dataset, 'names.json')));
const pixels = fs.readFileSync(path.join(dataset, 'test.rgb'));
const readRows = file => fs.readFileSync(file, 'utf8').trimEnd().split('\n').map(JSON.parse);
const proposals = readRows(proposalsPath);
const native = nativePath ? readRows(nativePath) : null;
assert.equal(pixels.length, names.length * area * 3);
assert.equal(proposals.length, names.length);
if (native) assert.equal(native.length, names.length);

function encode(owner, count) {
  const runs = Array.from({length:count}, () => []);
  for (let i=0; i<area; i++) {
    if (!owner[i]) continue;
    const run = runs[owner[i]-1];
    if (i%side && owner[i] === owner[i-1]) run[run.length-1]++;
    else run.push(i,1);
  }
  return runs;
}

function baseline(rgb, frame) {
  if (!frame) {
    const boxes = multiSizeParcelBoxes(rgb,side,side,3);
    return {boxes,owner:parcelMasks(rgb,side,side,boxes,3)};
  }
  const boxes = frame.objects.map(([x,y,w,h])=>({x,y,w,h}));
  const owner = new Uint16Array(area);
  let end = 0;
  for (const [offset,length,id] of frame.maskRuns) {
    assert.ok(offset>=end && length>0 && offset+length<=area && id>0 && id<=boxes.length);
    end = offset+length;
    owner.fill(id,offset,end);
  }
  return {boxes,owner};
}

fs.mkdirSync(output,{recursive:true});
const beforeFile = fs.openSync(path.join(output,'baseline.jsonl'),'w');
const afterFile = fs.openSync(path.join(output,'combined.jsonl'),'w');
try {
  for (const [i,image] of names.entries()) {
    assert.equal(proposals[i].image,image);
    const rgb = pixels.subarray(i*area*3,(i+1)*area*3);
    const {boxes,owner} = baseline(rgb,native?.[i]);
    const before = encode(owner,boxes.length);
    const sorted = proposals[i].proposals.slice().sort((a,b)=>b.score-a.score);
    for (const {score,xyxy} of sorted) {
      if (score<0.5) continue;
      assert.ok(xyxy.length===4 && xyxy.every(v=>Number.isFinite(v) && v>=0 && v<=side));
      const [x,y,right,bottom] = xyxy;
      if (right<=x || bottom<=y) continue;
      const box = {x,y,w:right-x,h:bottom-y,score};
      const next = boxes.slice();
      restoreCartonPatches(rgb,side,side,3,next,[box]);
      if (next.length===boxes.length) continue;
      const refined = parcelMasks(rgb,side,side,[box],3);
      let total=0, free=0;
      for (let j=0;j<area;j++) {
        if (refined[j]) {total++; if (!owner[j]) free++;}
      }
      if (!free || free<.8*total) continue;
      boxes.push(box);
      for (let j=0;j<area;j++) if (refined[j] && !owner[j]) owner[j]=boxes.length;
    }
    const after = encode(owner,boxes.length);
    assert.deepEqual(after.slice(0,before.length),before);
    fs.writeSync(beforeFile,JSON.stringify({image,runs:before})+'\n');
    fs.writeSync(afterFile,JSON.stringify({image,runs:after})+'\n');
  }
} finally {
  fs.closeSync(beforeFile);
  fs.closeSync(afterFile);
}
