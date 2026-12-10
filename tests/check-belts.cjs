// Run with the original BRS2 samples. No frames or labels are model inputs.
const {spawn}=require('node:child_process');
const path=require('node:path');
const assert=require('node:assert/strict');
const {beltParcels}=require('../warehouse/parcels.js');
const frames=[0,75,150,270,101,206,316,412];
const manual={SLAM:[3,3,3,4,2,3,4,5],SICK:[2,3,3,2,3,3,1,3],Fanuc:[1,1,2,2,1,2,2,1]};
(async()=>{
 let exact=0,total=0,error=0,additional=0;
 for(const [name,ref] of Object.entries(manual)){
  const ff=spawn('ffmpeg',['-v','error','-i',path.join(process.argv[2],name+'.webm'),'-an','-vf','scale=540:304','-fps_mode','passthrough','-pix_fmt','rgba','-f','rawvideo','-'],{stdio:['ignore','pipe','inherit']});
  const exit=new Promise((resolve,reject)=>{ff.on('error',reject);ff.on('close',resolve)});
  const raw=Buffer.alloc(540*304*4),samples=[];
  let at=0,i=0;
  for await(let chunk of ff.stdout)while(chunk.length){
   const size=Math.min(raw.length-at,chunk.length);
   chunk.copy(raw,at,0,size);chunk=chunk.subarray(size);at+=size;
   if(at!==raw.length)continue;
   at=0;
   const boxes=beltParcels(raw,name);
   assert.ok(boxes.every(b=>b.w>0&&b.h>0&&b.state>=0&&b.state<=2));
   if(frames.includes(i))samples[frames.indexOf(i)]=boxes.length;
   i++;
  }
  assert.equal(await exit,0);assert.equal(at,0);assert.equal(samples.length,ref.length);
  console.log(name,i,'frames, manual',ref,'automatic',samples);
  samples.forEach((v,j)=>{if(j>=4)additional+=Number(v===ref[j]);exact+=Number(v===ref[j]);error+=Math.abs(v-ref[j]);total++});
 }
 console.log({exact,total,additional,meanAbsoluteError:error/total});
})().catch(err=>{console.error(err);process.exitCode=1});
