const {execFileSync}=require('node:child_process');
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const [root,mode,out]=process.argv.slice(2);
assert.ok(['train','audit','negative'].includes(mode));
const size=304*304*3;
const model=mode==='audit'?require('./cluster-model.cjs'):null;
const reports=[],names=[];
if(mode==='negative')fs.mkdirSync(out);
const target=mode==='negative'?path.join(out,'test.rgb'):out;
if(!model)fs.writeFileSync(target,'');
for(const file of ['Heathrow.ogv','Krispy_Kreme.ogv','Conveyor.webm','Ramgoolam.webm']){
  const frames=execFileSync('ffmpeg',['-v','error','-i',path.join(root,'Extra',file),
    '-vf','fps='+(mode==='train'?2:1)+',scale=304:304','-pix_fmt','rgb24','-f','rawvideo','-'],{maxBuffer:80000000});
  assert.equal(frames.length%size,0);
  if(!model){
    fs.appendFileSync(target,frames);
    if(mode==='negative')for(let i=0;i<frames.length/size;i++)names.push(file+'@'+(i+.5));
    continue;
  }
  const errors=[];
  for(let i=0;i<frames.length/size;i++){
    const rgb=frames.subarray(i*size,(i+1)*size);
    const boxes=model.beltParcels(rgb,304,304,3);
    const owners=model.parcelMasks(rgb,304,304,boxes,3);
    assert.ok(!owners.some(Boolean),file+' unexpected mask at '+(i+.5));
    if(boxes.length)errors.push({second:i+.5,boxes});
  }
  reports.push({file,frames:frames.length/size,errors});
}
if(model){
  fs.writeFileSync(out,JSON.stringify(reports,null,2)+'\n');
  console.table(reports.map(r=>({file:r.file,frames:r.frames,falseFrames:r.errors.length})));
  assert.equal(reports.reduce((n,r)=>n+r.frames,0),174);
  assert.ok(reports.every(r=>!r.errors.length));
}
if(mode==='negative'){
  assert.equal(names.length,174);
  fs.writeFileSync(path.join(out,'names.json'),JSON.stringify(names));
  fs.writeFileSync(path.join(out,'test.json'),JSON.stringify(names.map(()=>[])));
}
