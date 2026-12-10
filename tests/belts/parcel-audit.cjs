// Compare box and display results on the same FFmpeg samples. Only clips
// listed in controls have ground truth for all one-second samples.
const {execFileSync:run}=require('node:child_process');
const fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict');
const [dir,baseline,out]=process.argv.slice(2);
const previous=require(path.resolve(baseline));
const {beltRaster,beltParcels}=require('../../warehouse/parcels.js');
const {cartonFaces}=require('../../warehouse/parcel-callouts.js');
const {parcelNumbers}=require('../../warehouse/parcel-numbers.js');
const controls=new Set(['Conveyor','Heathrow','Ramgoolam','Krispy_Kreme']);
const files=['SLAM.webm','SICK.webm','Fanuc.webm','Extra/SLAM-2.webm','Extra/Fanuc-2.webm',
 'Extra/Conveyor.webm','Extra/Heathrow.ogv','Extra/Ramgoolam.webm','Extra/Krispy_Kreme.ogv',
 'Extra/Docks-1.webm','Extra/Docks-2.webm','Independent/preview.mp4'];
function sample(f,detail=false){
 const file=path.join(dir,f),name=path.parse(f).name;
 const [w,h]=beltRaster(...run('ffprobe',['-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',file],{encoding:'utf8'}).trim().split(',').map(Number));
 const size=w*h*3,fps=detail?25:1;
 const raw=run('ffmpeg',['-v','error',...(detail?['-ss','1.5','-t','2']:[]),'-i',file,'-vf','fps='+fps+',scale='+w+':'+h,'-f','rawvideo','-pix_fmt','rgb24','-'],{maxBuffer:180000000});
 assert.equal(raw.length%size,0);
 const result={file:f,fps,frames:raw.length/size,oldBoxes:0,newBoxes:0,changed:0,withFaces:0};
 if(controls.has(name))Object.assign(result,{oldFalseFrames:0,falseFrames:0});
 const oldBelt=parcelNumbers(),belt=parcelNumbers();
 for(let i=0;i<result.frames;i++){
  const data=raw.subarray(i*size,(i+1)*size);
  const old=previous.beltParcels(data,w,h,3),boxes=beltParcels(data,w,h,3);
  result.oldBoxes+=old.length;result.newBoxes+=boxes.length;
  result.changed+=Number(JSON.stringify(old)!==JSON.stringify(boxes));
  if(controls.has(name)){
   result.oldFalseFrames+=Number(old.length>0);
   result.falseFrames+=Number(boxes.length>0);
  }
  for(const b of boxes)result.withFaces+=Number(!!cartonFaces(data,w,h,b,3));
  if(detail){
   oldBelt.frame(old,1000*i/fps,true,w/2);belt.frame(boxes,1000*i/fps,true,w/2);
  }
 }
 if(detail)Object.assign(result,{startSeconds:1.5,oldPasses:oldBelt.total,newPasses:belt.total});
 return result;
}
const results=files.map(f=>sample(f));
const detail=sample(files[0],true);
console.table(results);console.log(detail);
fs.writeFileSync(out,JSON.stringify({results,detail},null,2)+'\n');

if(process.argv.includes('--preserve')){
 for(const clip of [...results,detail]){
  if('falseFrames' in clip){
   assert.ok(clip.newBoxes<=clip.oldBoxes,clip.file);
   assert.ok(clip.falseFrames<=clip.oldFalseFrames,clip.file);
  }else assert.equal(clip.changed,0,clip.file);
 }
 assert.equal(detail.oldPasses,detail.newPasses);
 assert.ok(results.some(r=>'falseFrames' in r&&r.newBoxes<r.oldBoxes));
}
