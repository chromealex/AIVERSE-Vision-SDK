const {test}=require('node:test');
const assert=require('node:assert/strict');
const {flatMailers}=require('../warehouse/parcels.js');
const {parcelNumbers}=require('../warehouse/parcel-numbers.js');

function sample(rects,channels=3){
  const data=new Uint8ClampedArray(128*60*channels);
  for(const [x,y,w,h] of rects)for(let v=y;v<y+h;v++)for(let u=x;u<x+w;u++)
    data.set([190,166,149],(128*v+u)*channels);
  const proposal={x:14,y:10,w:90,h:32};
  return flatMailers(data,128,channels,proposal);
}
test('Staggered kraft faces split in either direction and RGB layout',()=>{
  for(const c of [3,4])for(const direction of [1,-1]){
    const rects=[0,1,2].map(i=>[16+i*28,22+direction*(i-1)*7,30,7]);
    const parts=sample(rects,c);
    assert.equal(parts.length,3);
    for(const [i,b] of parts.entries()){
      assert.equal(b.x,rects[i][0]);
      assert.equal(b.w,30);
      assert.ok(b.y<=rects[i][1]&&b.y+b.h>=rects[i][1]+7);
    }
    assert.equal(sample(rects.slice(0,2),c).length,1);
    assert.equal(sample([[16,14,43,9],[56,23,43,9]],c).length,2);
  }
});
test('One broad face, label gaps, thin stripes and tall blocks stay intact',()=>{
  for(const rects of [[[15,15,85,19]],[[15,15,32,8],[60,15,32,8]],
    [[16,13,28,2],[49,22,28,2]],[[16,13,22,17],[53,20,22,17]],[]])
    assert.deepEqual(sample(rects),[{x:14,y:10,w:90,h:32}]);
});
test('A flat package clears the stripe on either axis while small jitter stays inside',()=>{
  for(const vertical of [true,false]){
    const counter=parcelNumbers();
    for(const [i,center] of [62,52,48,52,46,57,45].entries()){
      const box=vertical?{x:center-21,y:30,w:42,h:18}:{x:30,y:center-21,w:18,h:42};
      counter.frame([box],40*i,vertical,50);
      assert.equal(counter.total,Number(i>=4));
    }
  }
});
test('A transient merged envelope cannot count in addition to the resolved pieces',()=>{
  const belt=parcelNumbers(),step=(ms,boxes)=>belt.frame(boxes,ms,true,100);
  const wide=x=>({x,y:10,w:80,h:30}),piece=x=>({x,y:18,w:30,h:10});
  step(0,[wide(72)]);
  step(40,[piece(74),piece(104),piece(134)]);
  step(80,[piece(65),piece(95),piece(125)]);
  step(120,[wide(50)]);
  assert.equal(belt.total,0);
  step(160,[piece(55),piece(85),piece(115)]);
  step(200,[piece(45),piece(75),piece(105)]);
  assert.equal(belt.total,1);
});
