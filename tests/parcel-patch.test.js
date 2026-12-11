const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=['cluster-boxes','dense-parcels','carton-patch-weights'].map(n=>
  fs.readFileSync(path.join(__dirname,'../warehouse/'+n+'.js'),'utf8')).join('\n');
const {patch,check,stable,restore}=new Function(src+
  ';return {patch:cartonPatchScore,check:consistentCartonPatch,stable:stableCartonMask,restore:restoreCartonPatches}')();
const b={x:0,y:270,w:33,h:34};

test('Carton patch scores ignore alpha, clamp border samples and reflect both axes',()=>{
  const results=[];
  for(const c of [3,4]){
    const pixels=new Uint8Array(304*304*c);
    for(let i=0;i<304*304;i++)for(let z=0;z<3;z++)pixels[i*c+z]=(i*7+z*13)%251;
    results.push([0,1,2,3].map(n=>patch(pixels,c,b,n&1,n&2)));
  }
  assert.deepEqual(results[0],results[1]);
  assert.ok(results[0].every(Number.isFinite));
  assert.equal(new Set(results[0]).size,4);
});

test('Elongated boxes need strong horizontal support, borderline boxes need every orientation',()=>{
  const tall={w:12,h:40};
  assert.ok(check(tall,()=>4));
  assert.equal(check(tall,()=>3.99),false);
  assert.ok(check(b,()=>2));
  for(let i=0;i<4;i++)assert.equal(check(b,(x,y)=>Number(x)+2*Number(y)===i?1.99:3),false);
});

test('Both resized masks must preserve at least 80% IoU and contain foreground',()=>{
  const whole=[1,1,1,1,1],four=[1,1,1,1,0],three=[1,1,1,0,0];
  assert.ok(stable(b,a=>a===b?whole:four));
  for(const sign of [-1,1])assert.equal(stable(b,a=>Math.sign(a.w-b.w)===sign?three:whole),false);
  assert.equal(stable(b,()=>[0,0,0]),false);
});

test('A later patch cannot duplicate an accepted box',()=>{
  const center={...b,x:80,y:70};
  assert.deepEqual(restore(null,304,304,3,[center],[{...center,x:81}]),[center]);
});

test('Clipped confirmation crops are skipped on all four sides before scoring',()=>{
  const edge=[{x:3,y:80},{x:269,y:80},{x:80,y:3},{x:80,y:269}];
  for(const p of edge){
    assert.deepEqual(restore(null,304,304,3,[],[{...p,w:32,h:32}]),[]);
  }
});
