const fs=require('node:fs'),path=require('node:path');
const src=['dense-count','cluster-weights','cluster-boxes','dense-parcel-weights','dense-parcels','parcel-quality'].map(name=>fs.readFileSync(path.join(__dirname,'../../warehouse/'+name+'.js'),'utf8')).join('\n');
const model=new Function('module',src+'\nreturn {denseParcelCandidates,denseParcelSelect,parcelQualityFeatures,parcelOverlap};')(undefined);
const frame=Buffer.alloc(304*304*3);
function read(bytes){
 for(let off=0;off<bytes.length;){
  const n=fs.readSync(0,bytes,off,bytes.length-off,null);
  if(!n)throw Error('Truncated training stream');
  off+=n;
 }
}
const header=Buffer.alloc(4);
for(;;){
 read(header);
 const count=header.readUInt32LE(0);
 if(!count)break;
 const data=Buffer.alloc(count);read(data);read(frame);
 const {group,boxes}=JSON.parse(data.toString('utf8'));
 const refs=boxes.map(([x,y,w,h])=>({x,y,w,h}));
 const candidates=model.denseParcelCandidates(frame,304,304,3);
 const proposals=model.denseParcelSelect(candidates,-1.2);
 for(const b of proposals){
  const iou=Math.max(0,...refs.map(r=>model.parcelOverlap(r,b)));
  const f=model.parcelQualityFeatures(frame,3,b,candidates);
  process.stdout.write(JSON.stringify([group,iou,...f])+'\n');
 }
}
