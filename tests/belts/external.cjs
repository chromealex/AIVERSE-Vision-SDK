// Fixed review boxes in the conveyor foreground. Background cartons in storage
// are outside the counting task. Greedy one-to-one matching prevents duplicated
// fragments from receiving credit for a single package.
const {execFileSync}=require('node:child_process');
const path=require('node:path');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const exportSplit=process.argv[3]==='--export-304';
const models=exportSplit?[]:process.argv.slice(3).map(p=>require(path.resolve(p)));
const names=[],labels=[],chunks=[];
if(exportSplit){
  assert.equal(process.argv.length,5,'Expected source directory and --export-304 output-directory');
}else if(!models.length)models.push(require('../../warehouse/parcels.js'));
const cases={
 'held.mp4':{height:270,filter:'fps=1/25',frames:[
 [[35,66,42,26],[63,73,43,33],[90,59,40,38],[181,124,36,39]],
 [[65,73,41,33],[90,61,40,35]],
 [[178,126,37,29]],
 [[24,69,44,31],[26,86,44,31],[71,63,43,26],[71,83,44,37],[59,113,42,43]],
 [[25,65,46,32],[25,88,44,28],[72,62,43,25],[74,82,43,30],[164,141,42,29]],
 [[32,68,46,27],[25,86,45,28],[73,61,42,28],[71,83,45,33]],
 [[35,68,42,28],[25,88,43,26],[174,124,38,33],[315,85,44,39]],
 [[39,60,40,29],[313,85,46,40]]
 ]},
 'top.mp4':{height:270,filter:'fps=1/12',frames:[
 [[96,68,42,27],[130,84,40,31],[109,101,43,33]],
 [[96,68,43,28],[129,83,42,28],[115,105,42,30],[175,81,29,30]],
 [[97,68,41,26],[130,82,40,30],[120,106,38,28]],
 [[97,68,40,27],[131,80,40,27],[181,100,23,26],[339,129,21,39]],
 [[97,68,41,27],[131,80,41,27],[318,95,41,41]],
 [[97,68,40,28],[179,76,39,33]],
 [[47,75,42,29],[90,71,41,28],[116,94,29,38]],
 [[90,70,42,29],[116,94,27,38],[171,99,19,30],[341,136,18,37]]
 ]},
 'cartons.mp4':{filter:'fps=1',frames:[
 [[200,47,112,95]],[[140,53,123,115],[266,43,94,83]],
 [[44,63,169,139],[177,44,114,97]],[[0,78,133,124],[117,54,132,120],[238,42,115,91]],
 [[18,65,182,137],[161,43,116,106]],[[0,81,104,121],[93,54,144,122]],
 [[0,61,181,141]],[[0,82,88,120]]
 ]}
};
function iou([x,y,w,h],b){
 const area=Math.max(0,Math.min(x+w,b.x+b.w)-Math.max(x,b.x))*Math.max(0,Math.min(y+h,b.y+b.h)-Math.max(y,b.y));
 return area/(w*h+b.w*b.h-area);
}
const audit={height:270,filter:'fps=1/25',start:210,frames:[
 [[31,61,44,33],[64,61,42,38],[91,59,39,39],[15,95,44,34],[69,103,43,32],[198,109,38,34]],
 [[31,61,44,33],[64,61,42,38],[91,59,39,39],[20,97,47,37],[82,94,47,34]],
 [[31,61,44,33],[64,61,42,38],[91,59,39,39],[16,97,45,28],[192,107,39,34]],
 [[32,77,43,23],[66,62,40,38],[91,59,39,39],[159,126,37,30]],
 [[66,62,40,38],[91,59,39,39]],
 [[173,127,34,29]],
 [[26,67,48,37],[63,62,43,38],[92,61,43,39],[21,94,44,35],[62,102,40,37],[87,93,39,39]],
 [[28,67,46,36],[64,62,42,38],[91,58,40,36],[20,91,44,37],[156,134,37,27]]
]};
for(const [file,{filter,frames,height=202,start=0}] of [...Object.entries(cases),['held.mp4',audit]]){
 const width=exportSplit?304:360,rows=exportSplit?304:height;
 const sz=width*rows*3;
 const raw=execFileSync('ffmpeg',['-v','error','-ss',String(start),'-i',path.join(process.argv[2],file),'-vf',filter+',scale='+width+':'+rows,'-frames:v',String(frames.length),'-f','rawvideo','-pix_fmt','rgb24','-'],{maxBuffer:sz*frames.length+1});
 assert.equal(raw.length,sz*frames.length);
 if(exportSplit){
  chunks.push(raw);
  frames.forEach((ref,i)=>{
   names.push(file+'-'+start+'-'+i);
   labels.push(ref.map(([x,y,w,h])=>[x*304/360,y*304/height,w*304/360,h*304/height]));
  });
  continue;
 }
 for(const model of models){
  let exact=0,error=0,matched=0,predicted=0,expected=0;
  const counts=frames.map((ref,i)=>{
   const boxes=model.beltParcels(raw.subarray(i*sz,(i+1)*sz),360,height,3);
   predicted+=boxes.length;expected+=ref.length;
   exact+=Number(boxes.length===ref.length);error+=Math.abs(boxes.length-ref.length);
   const pairs=ref.flatMap(a=>boxes.map(b=>({a,b,q:iou(a,b)}))).sort((a,b)=>b.q-a.q);
   const used=new Set();
   for(const {a,b,q} of pairs)if(q>=.5&&!used.has(a)&&!used.has(b)){
    matched++;used.add(a);used.add(b);
   }
   return boxes.length;
  });
  console.log(file,start,JSON.stringify({counts,exact,error,expected,predicted,matched}));
 }
}

if(exportSplit){
 const out=process.argv[4];
 assert.equal(new Set(names).size,32);
 assert.equal(labels.flat().length,101);
 fs.mkdirSync(out);
 fs.writeFileSync(path.join(out,'test.rgb'),Buffer.concat(chunks));
 fs.writeFileSync(path.join(out,'names.json'),JSON.stringify(names));
 fs.writeFileSync(path.join(out,'test.json'),JSON.stringify(labels));
}
