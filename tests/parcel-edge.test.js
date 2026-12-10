const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../warehouse/cluster-boxes.js'),'utf8');
const reconcile=new Function(src+';return reconcileParcelScales')();
const box=(x,y,score=-.8)=>({x,y,w:30,h:40,score});
const paired=(a,verify)=>reconcile([],[],[a],[{...a}],verify);

test('Only clipped multi-view candidates with a verified core bypass the normal cutoff',()=>{
  for(const a of [box(0,40),box(272,50),box(80,2),box(90,264)]){
    assert.equal(paired(a,()=>true).length,1);
    assert.equal(paired(a,()=>false).length,0);
    assert.equal(paired(a,undefined).length,0);
    assert.equal(reconcile([],[],[a,{...a}],[],()=>true).length,0);
  }
  for(const a of [box(3,3),box(271,261),box(0,10,-1)]){
    assert.equal(paired(a,()=>{throw Error('unexpected verification')}).length,0);
  }
});
test('A weaker border proposal cannot displace or duplicate an accepted carton',()=>{
  const strong=box(0,15,1.3),weak=box(0,19);
  const base=reconcile([strong],[],[],[]);
  assert.equal(base.length,1);
  assert.deepEqual(reconcile([strong],[],[weak],[{...weak}],()=>true),base);
});
