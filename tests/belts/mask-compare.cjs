// Compare the same detections, in the order enforced by mask-audit.cjs.
const fs=require('node:fs'),assert=require('node:assert/strict');
const [before,after,out]=process.argv.slice(2);
const read=file=>JSON.parse(fs.readFileSync(file));
const a=read(before),b=read(after);
assert.equal(a.frames.length,b.frames.length);
const counts={better:0,worse:0,same:0,gained:0,lost:0};
const changes=a.frames.map((f,i)=>{
  const g=b.frames[i];
  assert.equal(f.image,g.image);
  assert.deepEqual(f.rectangle,g.rectangle);
  assert.equal(f.mask.length,g.mask.length);
  const delta=g.mask.map((v,j)=>{
    const old=f.mask[j];
    counts[v>old?'better':v<old?'worse':'same']++;
    counts.gained+=Number(v>=.5&&old<.5);
    counts.lost+=Number(v<.5&&old>=.5);
    return v-old;
  });
  return {image:f.image,delta};
});
const summary={before:a.summary.mask,after:b.summary.mask,counts};
console.log(counts);
fs.writeFileSync(out,JSON.stringify({summary,changes},null,2)+'\n');
assert.equal(counts.lost,0);
assert.ok(summary.after.unmatched<=summary.before.unmatched);
assert.ok(summary.after.meanIoU>summary.before.meanIoU);
