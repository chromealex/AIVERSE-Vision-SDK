const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../warehouse/dense-parcels.js'),'utf8');
const {confirm,crop}=new Function('parcelConvolve','parcelOverlap',src+
  '\nreturn {confirm:confirmSmallParcel,crop:parcelCropAgreement}')(
  (pixels,size)=>{
    assert.equal(size,88);
    assert.ok(pixels.every(Number.isFinite));
    const out=new Float32Array(121*5);
    out[60]=pixels[0];
    out[60+121]=1;
    return out;
  },(original,predicted)=>predicted.x+predicted.w/2-original.x-original.w/2);

test('Small parcels need four votes with both confidence and overlap',()=>{
  const seen=[];
  assert.equal(confirm((span,mirror)=>{seen.push([span,mirror]);return [.5,.75]}),true);
  assert.deepEqual(seen,[[20,false],[20,true],[26,false],[26,true]]);
  let n=0;
  assert.equal(confirm(()=>++n<=3?[1,1]:n%2?[.49,1]:[1,.74]),false);
  assert.equal(n,8);
  n=0;
  assert.equal(confirm(()=>{n++;return [0,0]}),false);
  assert.equal(n,5);
});

test('Edge crops clamp all samples and undo horizontal reflection for RGB and RGBA',()=>{
  for(const c of [3,4]){
    const pixels=new Uint8Array(304*304*c).fill(224);
    for(const edge of [0,284]){
      const b={x:edge,y:edge,w:20,h:20};
      assert.deepEqual(crop(pixels,c,b,20,false),[1,8]);
      assert.deepEqual(crop(pixels,c,b,20,true),[1,-8]);
    }
  }
});
