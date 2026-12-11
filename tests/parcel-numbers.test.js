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
test('A joined carton silhouette cannot steal the next carton’s crossing',()=>{
 const belt=parcelNumbers(),carton=(x,w=100)=>({x,y:45,w,h:92});
 const show=(t,boxes)=>belt.frame(boxes,t,true,125);
 assert.deepEqual(show(0,[carton(0),carton(108)]).map(b=>b.id),[1,2]);
 for(const t of [20,40,60])show(t,[carton(0,200)]);
 assert.equal(belt.total,0);
 const [right]=show(80,[carton(55,110)]);
 assert.equal(right.id,2);
 assert.equal(right.done,true);
 assert.equal(belt.total,1);
});
test('Crossing timestamps distinguish observed centre passage from later confirmation',()=>{
 const belt=parcelNumbers({crossingTimes:true});
 let out;
 for(const [i,x] of [34,39,41,39,41,44].entries()) out=belt.frame([box(x)],i*40,true,50)[0];
 assert.deepEqual(out.crossedBetweenMs,[120,160]);
 assert.equal(out.confirmedAtMs,200);
 assert.equal(belt.total,1);
});
test('A missed observation leaves crossing time unknown when confirmation follows the gap',()=>{
 const belt=parcelNumbers({crossingTimes:true});
 belt.frame([box(35)],0,true,50);
 belt.frame([],40,true,50);
 const [out]=belt.frame([box(44)],80,true,50);
 assert.equal(out.crossedBetweenMs,null);
 assert.equal(out.confirmedAtMs,80);
});
