const test=require('node:test');
const assert=require('node:assert/strict');
const {parcelMasks,cartonFaces,parcelMaskCrop,beginParcelMaskFrame}=require('./belts/cluster-model.cjs');
const w=120,h=80,boxes=[{x:10,y:15,w:54,h:44},{x:58,y:12,w:50,h:48}];
const rgb=new Uint8Array(w*h*3).fill(60),rgba=new Uint8Array(w*h*4).fill(255);
for(let i=0;i<w*h;i++){
  const x=i%w,y=Math.floor(i/w);
  if(x>=12&&x<60&&y>=16+Math.abs(x-37)*.3&&y<55)rgb.set([165,124,80],i*3);
  if(x>=60&&x<108&&y>=15&&y<60-Math.abs(x-84)*.3)rgb.set([36,96,164],i*3);
  rgba.set(rgb.subarray(i*3,i*3+3),i*4);
}
test('Adjacent parcels have exclusive instance labels in RGB and RGBA',()=>{
  const owners=parcelMasks(rgb,w,h,boxes,3);
  assert.deepEqual(owners,parcelMasks(rgba,w,h,boxes));
  assert.deepEqual([...new Set(owners)].sort(),[0,1,2]);
  assert.equal(owners[35*w+36],1);
  assert.equal(owners[35*w+86],2);
  assert.equal(owners[0],0);
  assert.equal(owners[16*w+12],0);
});
test('No detections cannot create masks, including on textured frames',()=>{
  assert.equal(parcelMasks(rgb,w,h,[],3).some(Boolean),false);
  assert.throws(()=>parcelMasks(rgb,w,h,boxes,4));
});
test('A flat silhouette alone does not establish a carton lid',()=>{
  const flat=new Uint8Array(rgb.length).fill(130);
  const owners=parcelMasks(rgb,w,h,boxes,3);
  assert.equal(cartonFaces(flat,w,h,boxes[0],3,owners,1),null);
});
const fs=require('node:fs'),path=require('node:path');
const clean=new Function(fs.readFileSync(path.join(__dirname,'../warehouse/parcel-masks.js'),'utf8')+';return cleanParcelFragments;')();
test('Mask cleanup removes satellite pixels without deleting a small neighbour',()=>{
  const owners=new Uint16Array(100);
  for(let i=0;i<8;i++)owners.fill(1,10*i,10*i+6);
  owners[79]=1;owners[80]=2;owners[81]=2;
  clean(owners,10,2);
  assert.equal(owners[79],0);
  assert.equal(owners[80],2);
  assert.equal(owners[81],2);
  assert.equal(owners.filter(id=>id===1).length,48);
});
test('Opposite sides of the raster are disconnected',()=>{
  const owners=new Uint16Array(100);
  for(let i=0;i<8;i++)owners.fill(1,10*i,10*i+5);
  owners[9]=1;
  clean(owners,10,1);
  assert.equal(owners[9],0);
  assert.equal(owners[10],1);
});
const extendSides=new Function(fs.readFileSync(path.join(__dirname,'../warehouse/parcel-masks.js'),'utf8')+';return extendParcelSides;')();
test('A contrasting side can join its lid without crossing a neighbouring parcel',()=>{
  const owners=new Uint16Array(w*h),pixels=new Uint8Array(w*h*3).fill(150);
  const items=[{x:20,y:20,w:42,h:40},{x:55,y:20,w:42,h:40}];
  for(let y=21;y<58;y++)for(let x=22;x<70;x++){
    pixels.fill(15,3*(y*w+x),3*(y*w+x+1));
    if(y<36&&x<55)owners[y*w+x]=1;
    if(x>=60)owners[y*w+x]=2;
  }
  extendSides(pixels,w,h,3,items,owners);
  assert.equal(owners[46*w+35],1);
  assert.equal(owners[46*w+56],0);
  assert.equal(owners[46*w+61],2);
  assert.equal(owners[39*w+20],0);
});
test('Side recovery cannot create a mask or fill disconnected noise',()=>{
  const owners=new Uint16Array(w*h),pixels=new Uint8Array(w*h*3).fill(150);
  const items=[{x:20,y:20,w:42,h:40}];
  for(let y=43;y<56;y++)pixels.fill(0,3*(y*w+27),3*(y*w+42));
  extendSides(pixels,w,h,3,items,owners);
  assert.equal(owners.some(Boolean),false);
  for(let y=20;y<36;y++)owners.fill(1,y*w+23,y*w+55);
  const before=owners.slice();
  extendSides(pixels,w,h,3,items,owners);
  assert.deepEqual(owners,before);
});

test('Crop reuse follows the frame and geometry even when boxes are copied',()=>{
  const data=rgb.slice();
  const box=boxes[0], args=[data,w,h,box,3];
  const initial=parcelMaskCrop(...args);
  beginParcelMaskFrame(data);
  const first=parcelMaskCrop(...args);
  assert.deepEqual(first,initial);
  assert.equal(parcelMaskCrop(data,w,h,{...box},3),first);
  assert.notEqual(parcelMaskCrop(data,w,h,{...box,x:box.x+1},3),first);
  data.fill(90);
  beginParcelMaskFrame(data);
  const next=parcelMaskCrop(...args);
  assert.notDeepEqual(next.logits,first.logits);
  assert.deepEqual(next,parcelMaskCrop(data.slice(),w,h,box,3));
});
