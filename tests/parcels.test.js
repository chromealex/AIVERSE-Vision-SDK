const test=require('node:test');
const assert=require('node:assert/strict');
const {beltParcels,beltRaster}=require('../warehouse/parcels.js');
function frame(rects,shade=20,w=360,h=202){
 const pixels=new Uint8ClampedArray(w*h*4).fill(90);
 for(const [x,y,a,b] of rects)for(let j=y;j<y+b;j++)pixels.fill(shade,(w*j+x)*4,(w*j+x+a)*4);
 for(let i=3;i<pixels.length;i+=4)pixels[i]=255;
 return pixels;
}
test('Empty gray belt and indistinguishable packaging have no borders',()=>{
 for(const data of [frame([]),frame([[75,47,45,21]],90)])assert.deepEqual(beltParcels(data,360,202),[]);
 assert.throws(()=>beltParcels(new Uint8Array(10),360,202));
});
test('Dark packaging at different heights needs no camera profile',()=>{
 for(const shade of [0,15,32])for(const y of [24,75,120]){
  const boxes=beltParcels(frame([[80,y,50,24]],shade),360,202);
  assert.equal(boxes.length,1);
  const b=boxes[0];assert.ok(b.x<=105&&b.x+b.w>=105&&b.y<=y+12&&b.y+b.h>=y+12);
 }
});
test('Separated cartons on the same gray belt count twice',()=>{
 const pixels=frame([[50,75,44,18],[190,75,47,20]]);
 assert.equal(beltParcels(pixels,360,202).length,2);
});
test('Portrait and landscape sampling preserve orientation',()=>{
 assert.deepEqual(beltRaster(270,480),[170,304]);
 assert.deepEqual(beltRaster(854,480),[360,202]);
 assert.deepEqual(beltRaster(1920,1080),[360,202]);
});
