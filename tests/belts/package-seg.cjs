const fs=require('node:fs'),path=require('node:path');
const dir=process.argv[2];
const {beltParcels}=require(process.argv[3]?path.resolve(process.argv[3]):'../../warehouse/parcels.js');
const labels=JSON.parse(fs.readFileSync(path.join(dir,'test.json')));
const raw=fs.readFileSync(path.join(dir,'test.rgb')),size=304*304*3;
if(raw.length!==labels.length*size)throw Error('Incorrect frame count');
const names=JSON.parse(fs.readFileSync(path.join(dir,'names.json')));
if(names.length!==labels.length)throw Error('Incorrect filename count');
const frames=[];
let predicted=0,expected=0,matched=0,exact=0,mae=0;
labels.forEach((ref,i)=>{
 const boxes=beltParcels(raw.subarray(i*size,(i+1)*size),304,304,3);
 const pairs=[];
 for(const a of ref)for(const b of boxes){
  const [x,y,w,h]=a;
  const overlap=Math.max(0,Math.min(x+w,b.x+b.w)-Math.max(x,b.x))*Math.max(0,Math.min(y+h,b.y+b.h)-Math.max(y,b.y));
  const iou=overlap/(w*h+b.w*b.h-overlap);
  if(iou>=.5)pairs.push({a,b,iou});
 }
 const used=new Set();
 for(const {a,b} of pairs.sort((a,b)=>b.iou-a.iou)){
  if(used.has(a)||used.has(b))continue;
  used.add(a);used.add(b);matched++;
 }
 frames.push({image:names[i],expected:ref.length,predicted:boxes.length,matched:used.size/2,
   ...(process.argv.includes('--details')?{
     detected:ref.map(a=>used.has(a)),
     boxes:boxes.map(b=>[b.x,b.y,b.w,b.h,used.has(b)])
   }:{})});
 predicted+=boxes.length;expected+=ref.length;
 exact+=Number(boxes.length===ref.length);mae+=Math.abs(boxes.length-ref.length);
});
const summary={frames:labels.length,predicted,expected,matched,exact,mae:mae/labels.length,
 under:frames.filter(f=>f.predicted<f.expected).length,
 over:frames.filter(f=>f.predicted>f.expected).length,
 missedEntirely:frames.filter(f=>f.expected>0&&!f.predicted).length,
 precision:predicted?matched/predicted:null,recall:expected?matched/expected:null};
console.log(JSON.stringify(summary,null,2));
if(process.argv[4])fs.writeFileSync(process.argv[4],JSON.stringify({summary,frames},null,2)+'\n');
