const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../warehouse/cluster-boxes.js'),'utf8');
const recover=new Function(src+';return recoverStableParcels')();
const box={x:40,y:20,w:20,h:30,score:-.3};
const full=()=>new Uint16Array(20).fill(1);
test('Recovery requires independent support before running extra crops',()=>{
  const fail=()=>assert.fail('Unnecessary crop');
  for(const view of [[],[{...box,x:45}],[{...box,score:-1.3}]]){
    assert.deepEqual(recover([],[box],[view],fail),[]);
  }
  assert.deepEqual(recover([],[{...box,score:-.6}],[[box]],fail),[]);
  for(const edge of [{x:2},{x:280},{y:4},{y:270}]){
    const clipped={...box,...edge};
    assert.deepEqual(recover([],[clipped],[[clipped]],fail),[]);
  }
  assert.deepEqual(recover([box],[box],[[box]],fail),[box]);
});
test('Reject empty, unstable tight or unstable wide masks',()=>{
  for(const bad of [()=>true,b=>b.w<20,b=>b.w>20]){
    const render=b=>bad(b)?new Uint16Array(20):full();
    assert.deepEqual(recover([],[box],[[box]],render),[]);
  }
});
test('Preserve anchors and recover a stable neighbouring parcel only once',()=>{
  const anchor={...box,x:12},stronger={...box,score:0},calls=[];
  const result=recover([anchor],[box,stronger],[[box]],b=>{
    calls.push(b.w);
    assert.equal(b.x+b.w/2,50);
    assert.equal(b.y+b.h/2,35);
    return full();
  });
  assert.deepEqual(calls,[20,17,27]);
  assert.deepEqual(result,[anchor,stronger]);
});
