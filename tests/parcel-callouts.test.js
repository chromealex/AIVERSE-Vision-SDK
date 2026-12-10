const test=require('node:test');
const assert=require('node:assert/strict');
const {parcelCuboid,placeParcelLabels}=require('../warehouse/parcel-callouts.js');
test('Projected parcel corners fit short, tall and wide extents',()=>{
 for(const [x,y,w,h] of [[0,0,45,90],[89,10,57,20],[1000,655,350,105],[550,200,600,15]]){
  const vertices=parcelCuboid(x,y,w,h,1350);
  assert.equal(vertices.length,8);
  for(const [a,b] of vertices)assert.ok(a>=x-.001&&b>=y-.001&&a<=x+w+.001&&b<=y+h+.001);
 }
});
test('Nearby parcels get separate labels inside the canvas',()=>{
 for(const top of [1,170,380,660]){
  const items=[5,450,460,470,510,1200].map((x,i)=>({x,y:top+i*4,w:100,h:70,cx:x+50,width:190}));
  const labels=placeParcelLabels(items,1350,760);
  assert.equal(labels.length,items.length);
  for(const a of labels){
   assert.ok(a.x>=0&&a.x+a.width<=1350&&a.y>=0&&a.y+46<=760);
   for(const b of labels)if(a!==b)assert.ok(a.x+a.width<=b.x||b.x+b.width<=a.x||Math.abs(a.y-b.y)>=46);
  }
 }
});
