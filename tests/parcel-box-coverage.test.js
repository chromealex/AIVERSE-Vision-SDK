const test=require('node:test');
const assert=require('node:assert/strict');
const {coverage}=require('./belts/box-coverage.cjs');
const rect=x=>[x,0,x+10,0,x+10,10,x,10];
const run=(x,w=10)=>Array.from({length:10},(_,i)=>[i*304+x,w]).flat();
function example(){
  const source={image:'a',expected:7,boxes:[[0,0,10,10],[15,0,10,10],[30,0,2,10],[45,0,3,10],[60,0,4,10],[90,0,2,10]]};
  const frame={image:'a',expected:7,runs:[run(0),[],run(30),[],run(60,4),run(75,1)],
    detected:[true,false,true,false,false,false,false],mask:[1,0,1,0,.4,.1],rectangle:[1,1,.2,.3,.4,0]};
  return [['a'],[[0,15,30,45,60,75,105].map(rect)],{frames:[source]},
    {frames:[frame],summary:{mask:{expected:7,predicted:6,matched:2,unmatched:4}}}];
}
test('each parcel contributes once, separating missing boxes from mask refinement',()=>{
  const report=coverage(...example());
  assert.deepEqual(report.frames[0].cases,['both','boxOnly','maskOnly','boxOverlapWithoutMask','partialMask','maskBeyondBox','noBoxOverlap']);
  assert.deepEqual(report.groups.all,report.groups.small);
  assert.equal(report.groups.all.expected,7);
});
test('refuse inconsistent frames, impossible boxes and stale scores',()=>{
  for(const modify of [r=>r.image='b',r=>r.boxes.pop(),r=>r.boxes[0][0]=300,r=>r.boxes[0][2]=4]){
    const args=example();modify(args[2].frames[0]);assert.throws(()=>coverage(...args));
  }
});
