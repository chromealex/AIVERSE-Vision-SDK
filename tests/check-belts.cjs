// Run after tests/belts/frames.py. These review frames never enter training.
const fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict');
const {beltParcels}=require('../warehouse/parcels.js');
const labels=require('./belts/labels.json');
const review={SLAM:[3,2,4,3],'SLAM-2':[3,2,2,1],SICK:[3,4,3,5],Fanuc:[2,1,3,2],'Fanuc-2':[2,2,0,2],
  Conveyor:[0,0,0,0],Heathrow:[0,0,0,0],Krispy_Kreme:[0,0,0,0],Ramgoolam:[0,0,0,0],
  'Docks-1':null,'Docks-2':null};
const audit={...review,SLAM:[3,3,3,5],'SLAM-2':[1,3,1,1],SICK:[3,2,4,4],Fanuc:[1,1,3,2],'Fanuc-2':[1,2,2,1]};
const mode=process.argv[3]||'audit';
const manual=mode==='audit'?audit:review;
const metrics=[{exact:0,frames:0,error:0},{exact:0,frames:0,error:0}];
for(const [name,ref] of Object.entries(manual)){
 const [w,h]=labels[name]||[360,202],size=w*h*3;
 const raw=fs.readFileSync(path.join(process.argv[2],name+'-'+mode+'.rgb'));
 assert.equal(raw.length,size*4);
 const counts=Array.from({length:4},(_,i)=>{
  const boxes=beltParcels(raw.subarray(i*size,(i+1)*size),w,h,3);
  assert.ok(boxes.every(b=>b.w>0&&b.h>0&&b.x>=0&&b.y>=0&&b.x+b.w<=w&&b.y+b.h<=h));
  if(ref){
   const group=metrics[ref.some(Boolean)?0:1];
   group.frames++;group.exact+=Number(boxes.length===ref[i]);group.error+=Math.abs(boxes.length-ref[i]);
  }
  return boxes.length;
 });
 console.log(name,ref?.join('/')||'unscored',counts.join('/'));
}
console.log('Parcel views and negative controls',metrics);
