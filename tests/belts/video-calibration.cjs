// Fixed counts for visible packages (including partially visible ones held
// by the grippers). null = too much occlusion to score from the contact sheet.
// One label per sample irrespective of the number of predictions.
const {execFileSync}=require('node:child_process');
const fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict');
const {calibrateParcels}=require('../../warehouse/count-calibration.js');
const {denseParcelCount}=require('../../warehouse/dense-count.js');
const {beltParcels}=require('../../warehouse/parcels.js');
const sources=[
 ['held.mp4',17,[4,3,2,null,null,null,5,4,null,null,null,null,null,6,null,5,null,4,3,2,1,null,null,null]],
 ['top.mp4',4,[4,null,4,4,4,4,4,4,4,4,4,4,3,3,null,3,2,3,2,3,4,4,4,4]],
 ['cartons.mp4',1,[1,2,2,3,2,2,1,1]]
];
const [dir,file,controls]=process.argv.slice(2);
const frames=[];
for(const [source,step,refs] of sources){
 const decode=(w,h)=>execFileSync('ffmpeg',['-v','error','-i',path.join(dir,source),'-vf','fps=1/'+step+',scale='+w+':'+h,
   '-frames:v',String(refs.length),'-f','rawvideo','-pix_fmt','rgb24','-'],{maxBuffer:refs.length*w*h*3+1});
 const h=source==='cartons.mp4'?202:270;
 const square=decode(304,304),rgb=decode(360,h),rows=[];
 assert.equal(square.length,refs.length*304*304*3);
 assert.equal(rgb.length,refs.length*360*h*3);
 refs.forEach((actual,i)=>{
   if(actual===null)return;
   const ms=(i+.5)*step*1000;
   const automatic=denseParcelCount(square.subarray(i*304*304*3,(i+1)*304*304*3),304,304,3);
   const boxes=beltParcels(rgb.subarray(i*360*h*3,(i+1)*360*h*3),360,h,3).length;
   if(rows.length<6)rows.push({source,ms,actual,automatic,boxes,dense:true});
   const calibrated=calibrateParcels(rows,source,ms,automatic).value;
   const result=calibrateParcels(rows,source,ms,automatic,()=>boxes);
   const sorted=rows.map(r=>r.actual).sort((a,b)=>a-b);
   const median=calibrated==null?null:Math.round((sorted[2]+sorted[3])/2);
   frames.push({source,ms,actual,automatic,boxes,calibrated,median,revised:result.value,fallback:result.method==='boxes'});
 });
}
const held=frames.filter(f=>f.calibrated!=null);
function metrics(rows){
 const result={n:rows.length};
 for(const k of ['automatic','boxes','median','calibrated','revised']){
  const e=rows.map(f=>Math.abs(f[k]-f.actual));
  result[k]={mae:e.reduce((a,b)=>a+b,0)/e.length,exact:e.filter(v=>!v).length};
 }
 return result;
}
const results={all:metrics(held)};
for(const [name] of sources)results[name]=metrics(held.filter(f=>f.source===name));
if(controls){
 const labels=require('./labels.json');
 const negative=[];
 for(const name of ['Conveyor','Heathrow','Ramgoolam','Krispy_Kreme']){
  const [w,h]=labels[name],size=w*h*3,side=304*304*3;
  const rows=[];
  for(const split of ['review','audit']){
   const raw=fs.readFileSync(path.join(controls,name+'-'+split+'.rgb'));
   assert.equal(raw.length,size*4);
   const square=execFileSync('ffmpeg',['-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',w+'x'+h,'-i','-',
      '-vf','scale=304:304','-f','rawvideo','-pix_fmt','rgb24','-'],{input:raw,maxBuffer:side*4+1});
   for(let j=0;j<4;j++){
    const ms=rows.length*1000;
    const automatic=denseParcelCount(square.subarray(j*side,(j+1)*side),304,304,3);
    const boxes=beltParcels(raw.subarray(j*size,(j+1)*size),w,h,3).length;
    const r=calibrateParcels(rows,name,ms,automatic,()=>boxes);
    assert.notEqual(r.method,'boxes');
    negative.push({name,automatic,boxes,calibrated:r.value});
    rows.push({source:name,ms,dense:true,actual:0,automatic});
   }
  }
 }
 const scored=negative.filter(r=>r.calibrated!==null);
 results.controls={frames:negative.length,rawFalse:negative.filter(r=>r.automatic>0).length,
  boxFalse:negative.filter(r=>r.boxes>0).length,afterSix:scored.length,
  calibratedFalse:scored.filter(r=>r.calibrated>0).length};
}
console.log(results);
fs.writeFileSync(file,JSON.stringify({results,frames},null,2)+'\n');
