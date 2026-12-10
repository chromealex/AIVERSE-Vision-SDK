const {test}=require('node:test');
const assert=require('node:assert/strict');
const {select,group,instrument}=require('./belts/parcel-proposals.cjs');
const {beltParcels}=require('./belts/cluster-model.cjs');

test('Proposal diagnostics reserve a shared box once and ignore zero overlap',()=>{
  const {parcelOverlap}=instrument();
  const box=x=>({x,y:5,w:20,h:10});
  const left=box(0),right=box(25),proposals=[left,right];
  assert.deepEqual(select([box(1),box(3),box(70)],proposals,parcelOverlap),[left]);
  assert.deepEqual(select([box(24),box(1)],proposals,parcelOverlap),[right,left]);
  assert.deepEqual(select([box(0)],[],parcelOverlap),[]);
});
test('Diagnostic groups partition missed labels without double counting',()=>{
  const row={labels:0,matched:0,selectedOnly:0,referenceOnly:0,unresolved:0};
  const all=[row,row,row,row];
  group(all,[true,false,false,false],[true,true,false,false],[true,true,true,false]);
  assert.deepEqual(row,{labels:4,matched:1,selectedOnly:1,referenceOnly:1,unresolved:1});
  assert.throws(()=>group(all,[],[],[]));
});
test('Observing the compact model preserves its output and clears prior proposals',()=>{
  const model=instrument(),rgb=new Uint8Array(304*304*3);
  for(let i=0;i<rgb.length;i++){
    const x=Math.floor(i/3)%304,y=Math.floor(i/912);
    rgb[i]=x%48>3&&y%96>4?[210,181,146][i%3]:60;
  }
  const first=model.detect(rgb);
  assert.ok(first.proposals.length>first.boxes.length&&first.boxes.length>0);
  assert.deepEqual(first.boxes,beltParcels(rgb,304,304,3));
  rgb.fill(127);
  assert.deepEqual(model.detect(rgb),{boxes:[],proposals:[]});
});
