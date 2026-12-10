const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../warehouse/cluster-boxes.js'),'utf8');
const merge=new Function(src+';return mergeParcelViews')();
const {beltParcels}=require('./belts/cluster-model.cjs');
const box=(x,score=-.3)=>({x,y:30,w:40,h:26,score});

test('Two weak views of a carton support one box, one weak view does not',()=>{
  assert.equal(merge([box(1)],[]).length,0);
  assert.equal(merge([],[box(1)]).length,0);
  const a=merge([box(1)],[box(3)]);
  assert.equal(a.length,1);
  assert.equal(a[0].x,2);
  assert.equal(merge([box(1),box(3)],[]).length,0);
});
test('Touching cartons stay separate and cannot share a mirror prediction',()=>{
  assert.equal(merge([box(0),box(40)],[box(1),box(41)]).length,2);
  assert.equal(merge([box(0),box(26)],[box(13)]).length,1);
  assert.equal(merge([box(0,.5),box(1,.4)],[]).length,1);
});
test('Confident single boxes survive and merged edges stay inside the belt',()=>{
  assert.equal(merge([],[box(50,.3)]).length,1);
  const [b]=merge([box(264)],[{...box(263),w:41}]);
  assert.ok(b.x+b.w<=304);
});
test('Empty belt is rejected in both pixel formats',()=>{
  for(const c of [3,4])assert.deepEqual(beltParcels(new Uint8Array(304*304*c).fill(117),304,304,c),[]);
  assert.throws(()=>beltParcels(new Uint8Array(3),304,304,3));
});
const reconcile=new Function(src+';return reconcileParcelScales')();
test('Scale changes preserve strong original fits without double counting',()=>{
  const base=merge([box(30,.15)],[box(32,.1)]);
  assert.equal(base.length,1);
  assert.deepEqual(reconcile([box(30,.15)],[box(32,.1)],[box(34,.2)],[box(33,.3)]),base);
});
test('Multiple sizes can recover a weak parcel, same-view duplicates cannot',()=>{
  const a=box(42,-.45);
  assert.equal(reconcile([a],[],[],[]).length,0);
  assert.equal(reconcile([a,{...a},{...a}],[],[],[]).length,0);
  assert.equal(reconcile([a],[],[{...a}],[{...a}]).length,1);
  assert.equal(reconcile([a],[],[box(100,-.45)],[box(155,-.45)]).length,0);
});
test('Only borderline, non-duplicate scale candidates request mask verification',()=>{
  let calls=0;
  const accept=()=>{calls++;return true};
  const scan=(s,fn)=>reconcile([],[],[box(10,s)],[],fn);
  assert.equal(scan(.79,accept).length,0);
  assert.equal(scan(1.19,accept).length,1);
  assert.equal(reconcile([box(10,.9)],[],[],[],accept).length,1);
  assert.equal(calls,0);
  assert.equal(scan(.8,()=>false).length,0);
  assert.equal(scan(.8,accept).length,1);
  assert.equal(calls,1);
});
test('Parcel verification counts only high-confidence crop pixels',()=>{
  const masks=fs.readFileSync(path.join(__dirname,'../warehouse/parcel-masks.js'),'utf8');
  const core=new Function(masks+';return parcelCore')();
  const values=new Float32Array(24*24).fill(2);
  values.fill(3,0,175);
  assert.equal(core(values),false);
  values[175]=3;
  assert.equal(core(values),true);
});
