const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const source=fs.readFileSync(require.resolve('../warehouse/dense-parcels.js'),'utf8');
const candidate={x:24,y:12,w:30,h:30,score:1};
function run({ink=true,mirror=true,reference=true,core=90,patch=-1,boxes=[],channels=3}={}){
  const rgb=new Uint8Array(304*304*channels).fill(230);
  if(ink)for(let y=12;y<42;y++)for(let x=24;x<32;x++)rgb[(y*304+x)*channels]=100;
  const restore=new Function('patch','sortingLayers','unpackCluster','clusterView','parcelOverlap','parcelMaskCrop',
    source+'\ncartonPatchScore=()=>patch;return restorePrintedCartons;')(patch,[],x=>x,(_,c,n,flip)=>flip&&!mirror?[]:[candidate],
    (a,b)=>a===b?1:0,()=>({logits:Array(core).fill(3)}));
  return restore(rgb,channels,boxes,()=>reference?[candidate]:[]);
}
test('printed cartons require ink, both views, detector support and a foreground core',()=>{
  for(const opt of [{ink:false},{mirror:false},{reference:false},{core:89}])assert.deepEqual(run(opt),[]);
  for(const channels of [3,4])assert.deepEqual(run({channels}),[candidate]);
});
test('existing boxes have priority and cannot be duplicated',()=>{
  const existing=[candidate];
  assert.equal(run({boxes:existing}),existing);
  assert.deepEqual(existing,[candidate]);
});

test('weak proposals still require reflected support, printed context and a mask',()=>{
  assert.deepEqual(run({reference:false,patch:6}),[candidate]);
  for(const opt of [{ink:false},{mirror:false},{core:89},{patch:4}]){
    assert.deepEqual(run({reference:false,patch:6,...opt}),[]);
  }
});
test('a single poor view vetoes an otherwise strong printed patch',()=>{
  const agree=new Function(source+'\nreturn printedPatchAgreement')();
  for(const weak of [0,1,2,3]){
    assert.equal(agree((x,y)=>Number(x)+2*Number(y)===weak?2:10),false);
  }
  assert.equal(agree(()=>5),true);
  assert.equal(agree(()=>NaN),false);
});
