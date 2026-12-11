const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=['cluster-boxes','dense-parcels'].map(n=>fs.readFileSync(
  path.join(__dirname,'../warehouse/'+n+'.js'),'utf8')).join('\n');
const make=new Function('parcelMasks','score',src+
  ';cartonPatchScore=score;return {agree:mirroredParcelAgreement,restore:restoreMirroredParcels}');
const b={x:1,y:0,w:4,h:2,score:.3};

test('Reflected masks map pixels within each row and resize about the reflected centre',()=>{
  const {agree}=make();
  const mask=[1,1,1,1,1,0,0,0,1,1,1,1,1,0];
  const flipped=[0,0,1,1,1,1,1,0,1,1,1,1,1,0];
  let calls=0;
  assert.ok(agree(b,7,2,mask,r=>{
    assert.equal(r.x+r.w/2,4);
    assert.equal(r.y+r.h/2,1);
    assert.equal(r.w,[4,3.6,4.4][calls++]);
    return flipped;
  }));
  assert.equal(calls,3);
  assert.equal(agree(b,7,2,mask,()=>mask),false);
  assert.equal(agree(b,7,2,[],()=>[]),false);
  for(const fail of [0,1,2]){
    let k=0;
    assert.equal(agree(b,7,2,mask,()=>k++===fail?flipped.map(()=>0):flipped),false);
  }
  assert.ok(agree({...b,h:1},10,1,Array(10).fill(1),()=>[0,...Array(9).fill(1)]));
});

test('Medium-scale evidence and two patch scores are required before computing masks',()=>{
  const {restore}=make(()=>assert.fail(),(data,c,box,flip)=>flip ? .99 : 2);
  for(const medium of [[],[{...b,score:-.81}],[{...b,x:4}],[b]])
    assert.deepEqual(restore(null,8,4,3,[],[b],medium),[]);
});

test('Mirror checks preserve RGB and RGBA channels and suppress overlapping duplicates',()=>{
  for(const c of [3,4]){
    const pixels=Uint8Array.from({length:8*4*c},(_,i)=>i);
    let calls=0;
    const {restore}=make((data,w,h,[box],channels)=>{
      assert.equal(channels,c);
      const direct=box===b;
      for(let y=0;y<h;y++)for(let x=0;x<w;x++)for(let z=0;z<c;z++)
        assert.equal(data[(w*y+x)*c+z],pixels[(w*y+(direct?x:w-1-x))*c+z]);
      calls++;
      return new Uint16Array(w*h).fill(1);
    },()=>1);
    assert.deepEqual(restore(pixels,8,4,c,[],[b,{...b}],[b]),[b]);
    assert.equal(calls,4);
  }
});

test('A mirrored strip cannot restore a mostly empty proposal',()=>{
  const {agree}=make();
  const box={x:1,y:0,w:10,h:2};
  const mask=new Uint8Array(24);
  for(const i of [1,2,3,4,5,13,14,15,16,17,0,11,12,23])mask[i]=1;
  assert.equal(agree(box,12,2,mask,()=>assert.fail()),false);
  mask[6]=1;
  const reflected=Uint8Array.from(mask,(_,i)=>mask[i+11-2*(i%12)]);
  assert.ok(agree(box,12,2,mask,()=>reflected));
});

test('Mirror recovery ignores flat highlights and background or alpha contrast',()=>{
  const contrast=new Function(src+';return parcelForegroundContrast')();
  const mask=Uint8Array.of(0,1,1,1,1,1,1,1,1,0);
  for(const channels of [3,4]){
    function check(shades){
      const data=Uint8Array.from({length:channels*mask.length},(_,i)=>
        i%channels===3?i*6:shades[Math.floor(i/channels)]);
      return contrast(data,channels,mask);
    }
    assert.equal(check([0,240,240,240,240,240,240,240,240,0]),false);
    assert.equal(check([0,12,240,240,240,240,240,240,252,0]),false);
    assert.equal(check([0,5,5,5,5,20,20,20,20,255]),false);
    assert.ok(check([0,5,5,5,5,21,21,21,21,255]));
    assert.ok(check([0,222,222,222,222,250,250,250,250,0]));
  }
  assert.equal(contrast([],3,[]),false);
});
