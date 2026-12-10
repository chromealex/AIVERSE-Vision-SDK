const test=require('node:test');
const assert=require('node:assert/strict');
const {parcelMasks,cartonFaces}=require('./belts/cluster-model.cjs');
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
