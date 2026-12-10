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
test('A pale blue printed sleeve surrounded by paper produces one box',()=>{
 const pixels=frame([],0);
 for(let y=72;y<99;y++)for(let x=115;x<155;x++){
  const color=x>=125&&x<145&&y>=75&&y<96?[186,224,247,255]:[246,246,244,255];
  pixels.set(color,(y*360+x)*4);
 }
 const boxes=beltParcels(pixels,360,202);
 assert.equal(boxes.filter(b=>b.x<=135&&b.x+b.w>135&&b.y<=86&&b.y+b.h>86).length,1);
});
test('Broad cardboard faces survive the small parcel size filter',()=>{
 const pixels=frame([]);
 for(let y=60;y<157;y++)for(let x=150;x<269;x++)
  pixels.set([168,155,146,255],(y*360+x)*4);
 const boxes=beltParcels(pixels,360,202);
 assert.ok(boxes.some(b=>b.w>=108&&b.h>=88));
});
const {parcelLightCount}=require('../warehouse/parcel-count.js');
test('Count review leaves RGBA intact and agrees with RGB',()=>{
 const rgba=frame([[80,120,50,24]],15),copy=rgba.slice();
 const rgb=rgba.filter((_,i)=>i%4!==3);
 const a=parcelLightCount(rgba,360,202,4,1);
 assert.equal(a,parcelLightCount(rgb,360,202,3,1));
 assert.deepEqual(rgba,copy);
 assert.equal(parcelLightCount(new Uint8Array(12),2,2,3,0),0);
 assert.equal(parcelLightCount(new Uint8Array(12).fill(200),2,2,3,2),2);
 assert.throws(()=>parcelLightCount(rgb,360,202,4,0));
});
const {denseParcelCount}=require('../warehouse/dense-count.js');
test('Dense count is bounded and ignores alpha without changing the frame',()=>{
 const pixels=frame([[55,55,50,45],[105,55,50,45],[155,55,50,45]]);
 const original=pixels.slice(),count=denseParcelCount(pixels,360,202);
 assert.ok(Number.isInteger(count)&&count>=0&&count<=24);
 assert.equal(count,denseParcelCount(pixels.filter((_,k)=>k%4!==3),360,202,3));
 assert.deepEqual(pixels,original);
 assert.equal(denseParcelCount(frame([]),360,202),0);
 assert.throws(()=>denseParcelCount(pixels,12,10));
});
test('Guide paint must continue into the belt, yellow wrapping alone is valid',()=>{
 const {conveyorPaint}=require('../warehouse/parcels.js');
 const w=60,h=40,b={x:15,y:12,w:30,h:16};
 for(const c of [3,4]){
  const data=new Uint8Array(w*h*c).fill(60);
  for(let y=17;y<23;y++)for(let x=15;x<45;x++)data.set([239,174,30],(y*w+x)*c);
  assert.equal(conveyorPaint(data,w,h,c,b),false);
  for(let y=17;y<23;y++)for(let x=0;x<w;x++)data.set([239,174,30],(y*w+x)*c);
  assert.equal(conveyorPaint(data,w,h,c,b),true);
  for(let y=12;y<28;y++)for(let x=15;x<45;x++)data.set([239,174,30],(y*w+x)*c);
  assert.equal(conveyorPaint(data,w,h,c,b),false);
 }
});
test('Overlapping kraft fronts separate across a soft shadow in either orientation',()=>{
 for(const mirrored of [false,true])for(const pair of [false,true]){
  const pixels=frame([]);
  for(let y=42;y<169;y++)for(let x=50;x<310;x++){
   if(!pair&&x>=182)continue;
   if(pair&&(x<182?y<65:y>145))continue;
   // Soft folds stay connected at the detector's four-pixel sampling scale.
   const shadow=Math.max(0,Math.min(1,(x-120)/16,(192-x)/16));
   const g=Math.round(170-35*shadow+Math.max(-35,Math.min(0,(266-x)*2)));
   pixels.set([g+13,g,g-10,255],(y*360+(mirrored?359-x:x))*4);
  }
  const boxes=beltParcels(pixels,360,202);
  assert.equal(boxes.length,pair?2:1);
  for(const x of pair?[110,245]:[110]){
   const centre=mirrored?359-x:x;
   assert.equal(boxes.filter(b=>b.x<=centre&&b.x+b.w>centre&&b.y<=100&&b.y+b.h>100).length,1);
  }
 }
});
