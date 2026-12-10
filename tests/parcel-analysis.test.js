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
  for(const invalid of [{format:'other'},{us:[0,0,1]},{us:[0,2,1]},{us:[2,3,4]},{us:[0]},
     {us:[0,2,NaN]},{frames:[[],[],[[300,300,5,4]]]},{frames:[[],[],[[1,1,1,0]]]},
     {frames:[[],[],[[1,1.5,2,3]]]},{frames:[[],[],[[1,1,2,3,4]]]},{us:[],frames:[]}]){
    assert.throws(()=>parcelAnalysis({...sample,...invalid},'abc'));
  }
});
