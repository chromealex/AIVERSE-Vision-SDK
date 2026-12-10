const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=['cluster-boxes','parcel-quality-weights','parcel-quality'].map(n=>
  fs.readFileSync(path.join(__dirname,'../warehouse/'+n+'.js'),'utf8')).join('\n');
const {features,score,model}=new Function(src+';return {features:parcelQualityFeatures,score:parcelQualityScore,model:parcelQualityModel}')();
const b={x:55,y:66,w:40,h:31,score:.3};

test('Patch features are translation invariant and use the same channels for RGB and RGBA',()=>{
  function patch(box,c){
    const data=new Uint8Array(304*304*c);
    for(let i=0;i<box.w;i++)for(let j=0;j<box.h;j++){
      data.set([i,j,73],((box.y+j)*304+box.x+i)*c);
    }
    return features(data,c,box,[box]);
  }
  const f=patch(b,3);
  assert.deepEqual(patch({...b,x:121,y:173},4),f);
  assert.equal(f.length,51);
  assert.ok(Number.isFinite(score(f)));
  assert.equal(model.mean.length,51);
  assert.ok(model.scale.every(v=>v>0));
  let n=51;
  for(const [w,bias] of model.layers){
    assert.equal(w.length,n*bias.length);n=bias.length;
  }
  assert.equal(n,1);
});

test('Corner samples clamp correctly and the centre cannot vote for itself',()=>{
  const data=new Uint8Array(304*304*3).fill(117);
  for(const x of [0,299])for(const y of [0,299]){
    const box={x,y,w:5,h:5,score:1};
    const f=features(data,3,box,[box,{...box,score:-.5},b]);
    assert.deepEqual(f.slice(4,8),[1,1,-.5,1]);
    assert.ok(f.every(Number.isFinite));
    assert.deepEqual(f.slice(12,20),[117,0,117,0,117,0,117,0]);
  }
});

test('Quality network clamps standardized inputs, uses ReLU only on hidden layers',()=>{
  const net={mean:[1,0],scale:[2,1],layers:[[[1,0,0,1],[0,0]],[[-2,1],[1]]]};
  assert.equal(score([101,-7],net),-9);
});
