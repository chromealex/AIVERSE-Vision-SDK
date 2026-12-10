// Run after frames.py. Aggregate count error only, no box matching.
const fs=require('node:fs'),path=require('node:path');
const {beltParcels}=require('../../warehouse/parcels.js');
const {parcelLightCount}=require('../../warehouse/parcel-count.js');
const labels=require('./labels.json'),groups=require('./count-labels.cjs');
const dir=process.argv[2],results={};
function add(bucket,actual,base,adjusted){
 const row=results[bucket]??={frames:0,baseError:0,adjustedError:0,baseExact:0,adjustedExact:0};
 row.frames++;row.baseError+=Math.abs(base-actual);row.adjustedError+=Math.abs(adjusted-actual);
 row.baseExact+=Number(base===actual);row.adjustedExact+=Number(adjusted===actual);
}
function measure(data,w,h,actual,group){
 const base=beltParcels(data,w,h,3).length;
 const adjusted=parcelLightCount(data,w,h,3,base);
 add(group,actual,base,adjusted);
 add(group+'/'+(actual===0?'empty':actual<4?'1-3':'4+'),actual,base,adjusted);
}
if(process.argv[3]==='package-seg'){
 const raw=fs.readFileSync(path.join(dir,'test.rgb')),size=304*304*3;
 const boxes=JSON.parse(fs.readFileSync(path.join(dir,'test.json')));
 if(raw.length!==size*boxes.length)throw Error('Incorrect frame count');
 boxes.forEach((items,i)=>measure(raw.subarray(i*size,(i+1)*size),304,304,items.length,'package-seg'));
}else for(const [split,clips] of Object.entries(groups)){
 for(const [name,counts] of Object.entries(clips)){
  if(!counts)continue;
  const [w,h]=labels[name],size=w*h*3;
  const raw=fs.readFileSync(path.join(dir,name+'-'+split+'.rgb'));
  if(raw.length!==size*counts.length)throw Error('Incorrect frame count');
  counts.forEach((actual,i)=>{
   const src=raw.subarray(i*size,(i+1)*size);
   for(const gain of [.7,1,1.3]){
    const sample=gain===1?src:src.map(v=>Math.min(255,Math.round(v*gain)));
    measure(sample,w,h,actual,split+'/'+gain);
   }
  });
 }
}
console.log(JSON.stringify(results,null,2));
