const {test}=require('node:test');
const assert=require('node:assert/strict');
const {beltParcels}=require('../warehouse/parcels.js');
const {parcelMasks}=require('./belts/cluster-model.cjs');

function scene(vertical,c,pair){
  const w=240,h=200,data=new Uint8Array(w*h*c).fill(60);
  const length=pair?54:44;
  for(let y=-4;y<28;y++)for(let x=-4;x<length+4;x++){
    const blue=y>=0&&y<24&&x>=0&&x<length&&(!pair||x<24||x>=30||Math.abs(y-12)<2);
    const i=((60+(vertical?x:y))*w+70+(vertical?y:x))*c;
    data.set(blue?[180,219,245]:[245,245,245],i);
  }
  if(c===4)for(let i=3;i<data.length;i+=4)data[i]=255;
  return {w,h,data,boxes:beltParcels(data,w,h,c)};
}

test('A narrow ink bridge separates into two sleeves with distinct mask owners',()=>{
  for(const axis of [true,false])for(const c of [3,4]){
    const {w,h,data,boxes}=scene(axis,c,true);
    assert.equal(boxes.length,2);
    const pixels=parcelMasks(data,w,h,boxes,c);
    for(const [i,t] of [12,42].entries()){
      const x=70+(axis?12:t),y=60+(axis?t:12),b=boxes[i];
      assert.ok(x>=b.x&&x<b.x+b.w&&y>=b.y&&y<b.y+b.h);
      assert.equal(pixels[y*w+x],i+1);
    }
  }
});
test('A single wide printed face stays intact without a valley',()=>{
  for(const axis of [true,false])for(const c of [3,4])
    assert.equal(scene(axis,c,false).boxes.length,1);
});
