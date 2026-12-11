const test=require('node:test');
const assert=require('node:assert/strict');
const {parcelAnalysis}=require('../warehouse/parcel-analysis.js');
const sample={format:'parcel-304-v1',sha256:'abc',us:[0,33000,100000],
  frames:[[[1,2,3,4]],[],[[300,300,4,4],[12,16,30,39]]]};
test('Presentation timestamps support variable rates, empty frames and backward seeking',()=>{
  const read=parcelAnalysis(sample,'abc');
  assert.equal(read(.032999).length,1);
  assert.deepEqual(read(.033),[]);
  assert.deepEqual(read(.099),[]);
  assert.equal(read(.1).length,2);
  assert.equal(read(2).length,2);
  assert.deepEqual(read(0),[{x:1,y:2,w:3,h:4}]);
});
test('Reject a foreign clip, non-monotonic times, non-integer or out-of-bounds boxes',()=>{
  assert.throws(()=>parcelAnalysis(sample,'xyz'));
  for(const invalid of [{format:'other'},{us:[0,0,1]},{us:[0,2,1]},{us:[-1,3,4]},{us:[0]},
     {us:[0,2,NaN]},{frames:[[],[],[[300,300,5,4]]]},{frames:[[],[],[[1,1,1,0]]]},
     {frames:[[],[],[[1,1.5,2,3]]]},{frames:[[],[],[[1,1,2,3,4]]]},{us:[],frames:[]}]){
    assert.throws(()=>parcelAnalysis({...sample,...invalid},'abc'));
  }
});

const {parcelNumbers}=require('../warehouse/parcel-numbers.js');
test('Sparse display callbacks retain every offline crossing and the final parcel ID',()=>{
  const read=parcelAnalysis({...sample,us:[0,80000,150000,230000,330000,460000,600000],
    frames:[80,100,120,140,160,180,200].map(x=>[[x,12,40,28]])},'abc');
  const belt=parcelNumbers(),step=(row,t)=>belt.frame(row,t,true,152);
  assert.equal(read(0,step)[0].id,1);
  assert.equal(read(.33)[0].x,160); // inspection must not consume frames
  assert.deepEqual(read(.6,step),[{x:200,y:12,w:40,h:28,id:1,done:true}]);
  assert.equal(read(.65,step)[0].id,1);
  assert.equal(belt.total,1);
  read(0,step);
  assert.equal(belt.total,0);
  read.reset();belt.reset();
  assert.equal(read(.6,step)[0].done,false);
  assert.equal(belt.total,0);
});
test('Replay preserves empty frames, sub-millisecond timestamps and first load mid-clip',()=>{
  const read=parcelAnalysis({...sample,us:[0,120,310]},'abc'),seen=[];
  const visit=(row,t)=>seen.push([t,row.length]);
  read(0,visit);read(1,visit);
  assert.deepEqual(seen,[[0,1],[.12,0],[.31,2]]);
  read.reset();seen.length=0;read(.00031,visit);
  assert.deepEqual(seen,[[.31,2]]);
});

test('Imported instance pixels retain their owner across replay and seeking',()=>{
  const {analysisMaskOwners}=require('../warehouse/parcel-analysis.js');
  const start=2*304+1;
  const read=parcelAnalysis({...sample,masks:[[[start,2]],[],[[],[16*304+12,1]]]},'abc');
  assert.deepEqual(Array.from(analysisMaskOwners(read(0)).slice(start,start+3)),[1,1,0]);
  assert.equal(analysisMaskOwners(read(.1))[16*304+12],2);
  assert.deepEqual(read(0)[0].runs,[start,2]);
  for(const first of [[[start,4]],[[start,-1]],[[start]],[[start,1,start,1]]]){
    assert.throws(()=>parcelAnalysis({...sample,masks:[first,[],[[],[]]]},'abc'));
  }
  assert.throws(()=>parcelAnalysis({...sample,frames:[[[1,2,3,4],[1,2,3,4]],[],[]],
    masks:[[[start,2],[start,1]],[],[]]},'abc'));
});

test('Delayed MP4 start preserves silence and mask ownership across variable frame durations',()=>{
  const read=parcelAnalysis({...sample,us:[400000,433333,500000],
    masks:[[[609,2]],[],[[],[16*304+12,1]]]},'abc');
  assert.deepEqual(read(.399999),[]);
  assert.deepEqual(read(.4)[0].runs,[609,2]);
  assert.deepEqual(read(.433333),[]);
  assert.equal(read(.5).length,2);
  assert.deepEqual(read(.41)[0].runs,[609,2]);
  const seen=[];
  const visit=(row,t)=>seen.push([t,row.length]);
  read(.2,visit);read(.5,visit);
  assert.deepEqual(seen,[[200,0],[400,1],[433.333,0],[500,2]]);
  read.reset();seen.length=0;read(.5,visit);
  assert.deepEqual(seen,[[500,2]]);
});
