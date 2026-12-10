const test=require('node:test');
const assert=require('node:assert/strict');
const {parcelNumbers}=require('../warehouse/parcel-numbers.js');
const box=(x,y=20)=>({x,y,w:20,h:16});
test('One parcel keeps its number and counts just once through reversals and redraws',()=>{
 const belt=parcelNumbers();
 for(const [i,x] of [27,34,40,44,51,43,37,29,39,47].entries()){
  const entry=belt.frame([box(x)],i*50,true,50)[0];
  assert.equal(entry.id,1);
  assert.equal(entry.done,i>=3);
  assert.equal(belt.total,Number(i>=3));
  assert.equal(belt.frame([box(x)],i*50,true,50)[0].id,1);
 }
});
test('No passes for jitter or a parcel first seen on the stripe',()=>{
 const belt=parcelNumbers();
 [40,41,39,40,41,44,49].forEach((x,i)=>belt.frame([box(x)],i*40,true,50));
 assert.equal(belt.total,0);
});
test('Two packages in different rows retain separate numbers when order changes',()=>{
 const belt=parcelNumbers();
 belt.frame([box(31),box(49,60)],0,true,50);
 belt.frame([box(41,60),box(39)],90,true,50);
 const both=belt.frame([box(34,60),box(45)],180,true,50);
 assert.deepEqual(both.map(b=>b.id),[2,1]);
 assert.equal(belt.total,2);
});
test('Short gaps keep the ID, long gaps expire it, seek and reset clear totals',()=>{
 const belt=parcelNumbers();
 belt.frame([box(10,33)],0,false,46);
 belt.frame([],100,false,46);
 assert.equal(belt.frame([box(10,43)],200,false,46)[0].id,1);
 assert.equal(belt.total,1);
 assert.equal(belt.frame([box(10,43)],800,false,46)[0].id,2);
 assert.equal(belt.frame([box(10,43)],0,false,46)[0].id,1);
 assert.equal(belt.total,0);
 belt.reset();assert.equal(belt.frame([box(1)],100,true,50)[0].id,1);
});
