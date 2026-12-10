const {test}=require('node:test');
const assert=require('node:assert/strict');
const {beltParcels}=require('../warehouse/parcels.js');

test('Two dark parcels keep distinct boxes on a lightly textured gray belt',()=>{
  for(const c of [3,4])for(const shade of [5,20,32])for(const width of [30,50]){
    const w=360,h=202,data=new Uint8ClampedArray(w*h*c);
    const starts=[72,135];
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const inside=y>=82&&y<82+Math.round(.48*width)&&starts.some(u=>x>=u&&x<u+width);
      const i=(y*w+x)*c;
      data[i]=data[i+1]=data[i+2]=inside?shade:85+(x*7+y*13)%5;
      if(c===4)data[i+3]=255;
    }
    const boxes=beltParcels(data,w,h,c).sort((a,b)=>a.x-b.x);
    assert.equal(boxes.length,2);
    for(const [i,b] of boxes.entries()){
      const center=starts[i]+width/2;
      assert.ok(b.x<=center&&center<b.x+b.w&&b.y<=88&&88<b.y+b.h);
    }
    assert.ok(boxes[0].x+boxes[0].w<=boxes[1].x);
  }
});
