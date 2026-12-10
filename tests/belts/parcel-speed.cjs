// node tests/belts/parcel-speed.cjs CLIP_DIRECTORY BASELINE_PARCELS_JS
// Alternate evaluation order on identical decoded frames. Exclude decoding and UI.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const current=require('../../warehouse/parcels.js');
const baseline=require(path.resolve(process.argv[3]));
function stats(times){
  times.sort((a,b)=>a-b);
  const mean=times.reduce((a,b)=>a+b)/times.length;
  return {meanMs:mean,p95Ms:times[Math.ceil(times.length*.95)-1],fps:1000/mean};
}
for(const [file,ref] of Object.entries(require('./parcel-passes.json'))){
  const clip=path.resolve(process.argv[2],file);
  assert.equal(crypto.createHash('sha256').update(fs.readFileSync(clip)).digest('hex'),ref.sha256);
  const dimensions=execFileSync('ffprobe',['-v','error','-select_streams','v:0','-show_entries',
    'stream=width,height','-of','csv=p=0',clip],{encoding:'utf8'}).trim().split(',').map(Number);
  const [w,h]=current.beltRaster(...dimensions),size=w*h*3;
  assert.deepEqual(baseline.beltRaster(...dimensions),[w,h]);
  const pixels=execFileSync('ffmpeg',['-v','error','-i',clip,'-map','0:v:0','-vf','scale='+w+':'+h,
    '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'],{maxBuffer:size*ref.frames+1024});
  assert.equal(pixels.length,size*ref.frames);
  const times=[[],[]],models=[baseline,current];
  let boxes=0;
  for(let i=-8;i<ref.frames;i++){
    const start=Math.max(0,i)*size,frame=pixels.subarray(start,start+size),out=[];
    for(const k of i%2?[1,0]:[0,1]){
      const t=performance.now();
      out[k]=models[k].beltParcels(frame,w,h,3);
      if(i>=0)times[k].push(performance.now()-t);
    }
    assert.deepEqual(out[1],out[0],file+' frame '+i);
    if(i>=0)boxes+=out[0].length;
  }
  console.log(JSON.stringify({file,w,h,frames:ref.frames,boxes,baseline:stats(times[0]),current:stats(times[1])}));
}
