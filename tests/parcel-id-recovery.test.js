const test=require('node:test');
const assert=require('node:assert/strict');
const {parcelNumbers,parcelAppearance}=require('../warehouse/parcel-numbers.js');

function replay(color,delay,supplyPixels=true){
  const tracker=parcelNumbers(),box={x:4,y:4,w:12,h:12};
  function show(time,value,shift=0){
    const rgba=new Uint8Array(24*24*4).fill(value);
    const sample=supplyPixels?b=>parcelAppearance(rgba,24,24,b):undefined;
    return tracker.frame([{...box,x:box.x+shift}],time,true,18,sample)[0].id;
  }
  for(const time of [0,33,66,100])assert.equal(show(time,85),1);
  tracker.frame([],200,true,18);
  return show(100+delay,color,1);
}
test('A stationary parcel can recover its number at the previous footprint',()=>{
  assert.equal(replay(90,650),1);
  assert.equal(replay(180,650),2);
  assert.equal(replay(85,800),2);
  assert.equal(replay(85,650,false),2);
});
test('Narrow clipped regions cannot supply a reliable appearance',()=>{
  assert.equal(parcelAppearance(new Uint8Array(8*8*4),8,8,{x:7,y:0,w:8,h:4}),null);
});

test('A carton moving past an occluded neighbour keeps its number', () => {
  const tracker = parcelNumbers();
  const box = x => ({x, y: 10, w: 40, h: 40});
  const run = (boxes, ms) => tracker.frame(boxes, ms, true, 80).map(b => b.id);
  assert.deepEqual(run([box(63), box(30)], 0), [1, 2]);
  for (let ms = 33; ms <= 330; ms += 33) {
    assert.deepEqual(run([box(30 + ms / 33)], ms), [2]);
  }
  assert.deepEqual(run([box(58)], 363), [2]);
  assert.equal(tracker.total, 0);
});

test('A small visible box has no recency advantage on a merged silhouette', () => {
  const tracker = parcelNumbers();
  const group = {x: 80, y: 48, w: 66, h: 75};
  const small = {x: 91, y: 58, w: 45, h: 38};
  const merged = {x: 53, y: 25, w: 98, h: 87};
  const run = (boxes, ms) => tracker.frame(boxes, ms, true, 180).map(b => b.id);
  assert.deepEqual(run([group, small], 0), [1, 2]);
  for (let ms = 33; ms <= 396; ms += 33) assert.deepEqual(run([small], ms), [2]);
  assert.deepEqual(run([merged], 429), [1]);
});
