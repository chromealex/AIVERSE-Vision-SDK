const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=['cluster-boxes','dense-parcels'].map(n=>fs.readFileSync(
  path.join(__dirname,'../warehouse/'+n+'.js'),'utf8')).join('\n');
const box={x:70,y:50,w:60,h:70,score:.3};
const shifted=x=>({...box,x});

function scan({first=[box],base=[],medium=[box],low=[box],original=[box],core=100,rank=2}={}){
  const detect=new Function('views','base','core','rank',src+`
    denseParcelModel=[];
    parcelSurfaceRegions=()=>[];
    denseParcelCandidates=()=>views.first;
    selectDenseParcels=()=>base.slice();
    clusterView=(_,c,size)=>views[size];
    const parcelQualityScore=()=>rank,parcelQualityFeatures=()=>[];
    const parcelMaskCrop=()=>({logits:new Float32Array(core).fill(3)});
    return multiSizeParcelBoxes;
  `)({first,160:medium,112:low,224:original},base,core,rank);
  return detect(new Uint8Array(304*304*3),304,304,3);
}

test('Two smaller views cannot promote the outline of a stack without a matching primary centre',()=>{
  assert.deepEqual(scan(),[box]);
  assert.deepEqual(scan({first:[{...box,h:32},{...box,h:34,y:86}]}),[]);
  assert.deepEqual(scan({first:[shifted(61)],low:[shifted(79)]}),[]);
  assert.deepEqual(scan({low:[]}),[]);
  assert.deepEqual(scan({core:99}),[]);
  assert.deepEqual(scan({rank:1.9}),[]);
});

test('When primary proposals are absent, all three raw centre scores must be nonnegative',()=>{
  const weak={...box,score:-.01};
  assert.deepEqual(scan({first:[]}),[box]);
  for(const name of ['medium','low','original']){
    assert.deepEqual(scan({first:[],[name]:[weak]}),[]);
  }
});

test('An accepted neighbour keeps its box and priority without duplicate additions',()=>{
  assert.deepEqual(scan({base:[shifted(78)]}),[shifted(78)]);
  assert.deepEqual(scan({base:[shifted(185)],medium:[box,shifted(71)]}),[shifted(185),box]);
});

test('Shipped model handles RGB and RGBA blanks and rejects invalid dimensions',()=>{
  const {beltParcels}=require('./belts/multi-size.cjs');
  for(const channels of [3,4]){
    const pixels=new Uint8Array(304*304*channels);
    assert.deepEqual(beltParcels(pixels,304,304,channels),[]);
    assert.throws(()=>beltParcels(pixels,303,304,channels),/304/);
  }
});
