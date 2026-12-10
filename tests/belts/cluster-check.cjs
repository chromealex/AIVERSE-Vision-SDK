// Compare the same images and proximity definition as dense-test.cjs.
const fs=require('node:fs'),assert=require('node:assert/strict');
const [labels,baseline,current,out]=process.argv.slice(2,6).map((p,i)=>i===3?p:JSON.parse(fs.readFileSync(p)));
assert.equal(labels.length,292);
const rows=labels.map((ref,i)=>{
  const old=baseline.frames[i],next=current.frames[i];
  assert.equal(old.image,next.image);
  assert.equal(old.expected,ref.length);
  assert.equal(next.expected,ref.length);
  const near=ref.filter(([x,y,w,h],j)=>ref.some(([l,t,a,b],k)=>j!==k&&
    Math.hypot(Math.max(0,x-l-a,l-x-w),Math.max(0,y-t-b,t-y-h))<=3)).length;
  return {old,next,close:ref.length>=2&&near*2>=ref.length};
});
function metrics(samples,key){
  const sum=f=>samples.reduce((n,r)=>n+r[key][f],0);
  const expected=sum('expected'),matched=sum('matched'),unmatched=sum('predicted')-matched;
  return {frames:samples.length,expected,matched,unmatched,precision:matched/(matched+unmatched),recall:matched/expected};
}
const result={};
for(const [name,subset] of Object.entries({all:rows,close:rows.filter(r=>r.close),eightPlus:rows.filter(r=>r.old.expected>=8)})){
  result[name]={before:metrics(subset,'old'),after:metrics(subset,'next')};
}
if(process.argv.includes('--details')){
  const bucket=()=>({retained:0,gained:0,lost:0,missed:0});
  const bySize={all:bucket(),under24:bucket(),from24to40:bucket(),from40to64:bucket(),atLeast64:bucket()};
  let moreFalse=0,fewerFalse=0;
  rows.forEach(({old,next},i)=>{
    const delta=next.predicted-next.matched-old.predicted+old.matched;
    moreFalse+=Number(delta>0);
    fewerFalse+=Number(delta<0);
    assert.equal(old.detected.length,labels[i].length);
    assert.equal(next.detected.length,labels[i].length);
    labels[i].forEach(([, ,w,h],j)=>{
      const side=Math.min(w,h);
      const group=side<24?'under24':side<40?'from24to40':side<64?'from40to64':'atLeast64';
      const outcome=old.detected[j]?(next.detected[j]?'retained':'lost'):(next.detected[j]?'gained':'missed');
      bySize.all[outcome]++;
      bySize[group][outcome]++;
    });
  });
  assert.equal(bySize.all.gained+bySize.all.retained,result.all.after.matched);
  assert.equal(bySize.all.lost+bySize.all.retained,result.all.before.matched);
  result.paired={bySize,moreFalse,fewerFalse};
}
fs.writeFileSync(out,JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
assert.ok(result.close.after.matched>result.close.before.matched);
assert.ok(result.all.after.precision>result.all.before.precision);
assert.ok(result.close.after.unmatched<=result.close.before.unmatched);
assert.ok(result.all.after.unmatched<=result.all.before.unmatched);
