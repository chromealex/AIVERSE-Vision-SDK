const test=require('node:test');
const assert=require('node:assert/strict');
const {audit,inspect}=require('./belts/mask-coverage.cjs');
const box=(x,y,w,h)=>[x,y,x+w,y,x+w,y+h,x,y+h];
const run=(x,y,w,h)=>Array.from({length:h},(_,j)=>[(y+j)*304+x,w]).flat();

test('One broad prediction sharing two parcels is not two matches',()=>{
  const polygons=[box(0,0,10,10),box(11,0,10,10),box(50,0,10,10)];
  const row={expected:3,runs:[run(0,0,21,10)],mask:[100/210],detected:[false,false,false]};
  const labels=inspect(polygons,row);
  assert.deepEqual(labels.map(r=>r.outcome),['sharedMajority','sharedMajority','untouched']);
  assert.deepEqual(labels.map(r=>r.near),[true,true,false]);
});

test('Coverage and one-to-one mask IoU distinguish misses, including subpixel labels',()=>{
  const polygons=[box(0,0,10,10),box(13,0,10,10),box(27,0,10,10),box(45,0,.1,.1)];
  const frame={image:'a',expected:4,runs:[run(0,0,5,10),run(13,0,4,10),run(27,0,7,10),run(34,0,3,10)],
               mask:[.5,.4,.7,0],detected:[true,false,true,false]};
  const report={frames:[frame],summary:{mask:{expected:4,matched:2,predicted:4,unmatched:2}}};
  const result=audit(['a'],[polygons],report);
  assert.deepEqual(result.frames[0].labels.map(x=>x.outcome),['matched','minority','matched','unscorable']);
  assert.equal(result.groups['small-near'].expected,2);
  assert.equal(result.groups['small-isolated'].matched,1);
  assert.equal(result.groups.all.unscorable,1);
  assert.throws(()=>audit(['b'],[polygons],report));
  assert.throws(()=>audit(['a'],[polygons],{...report,summary:{mask:{expected:3}}}));
  assert.throws(()=>inspect(polygons,{...frame,detected:[true,true,true,false]}),/Outdated/);
});

test('Fragments can cover the whole parcel without matching it',()=>{
  const frame={expected:1,runs:[run(0,0,4,10),run(4,0,4,10),run(8,0,2,10)],mask:[.4,0,0],detected:[false]};
  const [label]=inspect([box(0,0,10,10)],frame);
  assert.equal(label.outcome,'otherMiss');
  assert.equal(label.covered,100);
});

test('Invalid geometry or competing pixel owners fail closed',()=>{
  const frame={expected:1,runs:[[303,2]],mask:[0],detected:[false]};
  const p=[box(0,0,5,5)];
  assert.throws(()=>inspect(p,frame),/Bad mask run/);
  assert.throws(()=>inspect(p,{...frame,runs:[[0,2],[1,1]]}),/Overlapping/);
  assert.throws(()=>inspect([box(301,0,5,5)],frame));
  assert.throws(()=>inspect(p,{...frame,runs:[[0,2]]}),/scores/);
});
