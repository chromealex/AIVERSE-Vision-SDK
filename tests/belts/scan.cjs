// Sweep the full duration at one sample per second, including both Theora originals.
const {execFileSync}=require('node:child_process');
const fs=require('node:fs'),path=require('node:path');
const {beltRaster,beltParcels}=require('../../warehouse/parcels.js');
const dir=process.argv[2];
for(const name of fs.readdirSync(dir).filter(n=>/\.(webm|ogv)$/.test(n)).sort()){
 const file=path.join(dir,name);
 const dims=execFileSync('ffprobe',['-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',file],{encoding:'utf8'}).trim().split(',').map(Number);
 const [w,h]=beltRaster(...dims),size=w*h*3;
 const raw=execFileSync('ffmpeg',['-v','error','-i',file,'-vf','fps=1,scale='+w+':'+h,'-f','rawvideo','-pix_fmt','rgb24','-'],{maxBuffer:64000000});
 const counts=Array.from({length:raw.length/size},(_,i)=>beltParcels(raw.subarray(i*size,(i+1)*size),w,h,3).length);
 console.log(name,counts.length,counts.filter(Boolean).length,Math.max(...counts));
}
