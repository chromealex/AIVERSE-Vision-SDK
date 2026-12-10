const test=require('node:test');
const assert=require('node:assert/strict');
const {beltParcels}=require('../warehouse/parcels.js');
function frame(rects){
 const pixels=new Uint8ClampedArray(540*304*4);
 for(const [x,y,w,h] of rects)for(let i=x;i<x+w;i++)for(let j=y;j<y+h;j++)pixels.set([215,170,135,255],4*(540*j+i));
 return pixels;
}
test('Empty belts and out-of-zone packaging do not count',()=>{
 for(const profile of ['SLAM','SICK','Fanuc'])assert.deepEqual(beltParcels(frame([[100,12,100,60]]),profile),[]);
 assert.throws(()=>beltParcels(frame([]),'other'));
});
test('Separate packages have independent belt states',()=>{
 const img=frame([[180,222,31,16],[252,222,32,14],[320,222,30,14]]);
 const boxes=beltParcels(img,'SICK');
 assert.deepEqual(boxes.map(b=>b.state),[2,1,0]);
 assert.deepEqual(beltParcels(img,'SICK'),boxes);
});
test('SICK slanted tray link is not a parcel',()=>{
 const img=frame(Array.from({length:24},(_,i)=>[222+i,216+Math.floor(i*.75),1,10]));
 assert.equal(beltParcels(img,'SICK').length,0);
});
