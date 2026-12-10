const test=require('node:test');
const assert=require('node:assert/strict');
const {calibrateParcels}=require('../warehouse/count-calibration.js');
const samples=Array.from({length:6},(_,i)=>({source:'A',ms:i*1000,automatic:i+4,actual:8,dense:true}));
test('Only distinct earlier count reviews from this dense video qualify',()=>{
  const mixed=[...samples,...samples.map(r=>({...r,ms:r.ms+50,actual:21})),
    ...samples.map(r=>({...r,source:'B',actual:22})),...samples.map(r=>({...r,dense:false,actual:1})),
    {...samples[0],ms:6000,actual:19},{...samples[0],ms:7000,actual:24}].reverse();
  assert.deepEqual(calibrateParcels(mixed,'A',5999,11),{n:5,value:null});
  assert.deepEqual(calibrateParcels(mixed,'A',6000,11),{n:6,value:8});
  assert.deepEqual(calibrateParcels(mixed,'C',8000,11),{n:0,value:null});
});
test('Zero stays zero, malformed reviews are ignored and recalculation uses current values',()=>{
  assert.equal(calibrateParcels(samples,'A',6000,0).value,0);
  for(const actual of [25,-1,1.5,NaN])assert.equal(calibrateParcels([{...samples[0],actual},...samples.slice(1)],'A',6000,1).n,5);
  assert.equal(calibrateParcels(samples.map(r=>({...r,actual:3})),'A',6000,12).value,3);
});
