const {test}=require('node:test');
const assert=require('node:assert/strict');
const {parcelNumbers}=require('../warehouse/parcel-numbers.js');

function fixture(vertical=true){
  const belt=parcelNumbers();
  const show=(ms,...rects)=>belt.frame(rects.map(([x,w=100])=>
    vertical?{x,y:45,w,h:92}:{x:45,y:x,w:92,h:w}),ms,vertical,125);
  show(0,[0],[108]);
  show(40,[0]);
  return {belt,show};
}
for(const vertical of [true,false]){
  test('A partial dropout before a join preserves both labels on the '+(vertical?'x':'y')+' axis',()=>{
    const {belt,show}=fixture(vertical);
    show(100,[0,200]);
    assert.equal(belt.total,0);
    assert.deepEqual(show(500,[0],[75]).map(b=>b.id),[1,2]);
    assert.equal(belt.total,0);
    assert.equal(show(540,[0],[55])[1].done,true);
    assert.equal(belt.total,1);
    assert.equal(show(540,[0],[55])[1].id,2);
    assert.equal(belt.total,1);
    assert.equal(show(0,[55])[0].id,1);
    assert.equal(belt.total,0);
  });
}
test('Only an observed join extends the gap and both time limits apply',()=>{
  for(const [joins,end] of [[[],451],[[100],551],[[100,400,700],901]]){
    const {belt,show}=fixture();
    for(const t of joins)show(t,[0,200]);
    assert.ok(show(end,[90])[0].id>2);
    assert.equal(belt.total,0);
  }
});
