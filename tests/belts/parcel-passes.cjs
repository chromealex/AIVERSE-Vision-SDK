// Fixed-camera conveyor audit. Each hand-reviewed interval admits one event.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const {parcelAnalysis}=require('../../warehouse/parcel-analysis.js');
const {parcelNumbers}=require('../../warehouse/parcel-numbers.js');
const {beltRaster,beltParcels}=require('../../warehouse/parcels.js');

function score(windows,events){
  let end=-1;
  for(const [a,b] of windows){
    assert.ok(Number.isInteger(a)&&Number.isInteger(b)&&a>end&&b>=a);
    end=b;
  }
  const missed=windows.slice(),extra=[];
  for(const event of events){
    const i=missed.findIndex(([a,b])=>event.left&&event.frame>=a&&event.frame<=b);
    if(i<0)extra.push(event);
    else missed.splice(i,1);
  }
  return {matched:windows.length-missed.length,missed,extra};
}

function counter(line){
  const belt=parcelNumbers(),events=[],seen=new Set();
  return {events,step(boxes,ms,frame){
    const result=belt.frame(boxes,ms,true,line);
    for(const b of result)if(b.done&&!seen.has(b.id)){
      seen.add(b.id);
      events.push({frame,id:b.id,left:b.x+b.w/2<line});
    }
    return result;
  }};
}

function audit(dir,file,ref){
  const clip=path.resolve(dir,file);
  const hash=crypto.createHash('sha256').update(fs.readFileSync(clip)).digest('hex');
  assert.equal(hash,ref.sha256);
  const data=JSON.parse(fs.readFileSync(clip+'.parcels.json'));
  const read=parcelAnalysis(data,hash);
  const info=JSON.parse(execFileSync('ffprobe',['-v','error','-select_streams','v:0',
    '-show_entries','stream=width,height:frame=best_effort_timestamp_time','-of','json',clip]));
  const {width,height}=info.streams[0],pts=info.frames.map(f=>Number(f.best_effort_timestamp_time));
  assert.equal(pts.length,ref.frames);
  assert.deepEqual(data.us,pts.map(t=>Math.round((t-pts[0])*1e6)));
  const [w,h]=beltRaster(width,height),size=w*h*3;
  const pixels=execFileSync('ffmpeg',['-v','error','-i',clip,'-map','0:v:0','-vf','scale='+w+':'+h,
    '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'],{maxBuffer:size*ref.frames+1024});
  assert.equal(pixels.length,size*ref.frames);
  const light=counter(w/2),offline=counter(152),sparse=counter(152),skipped=counter(152);
  const index=new Map(data.us.map((t,i)=>[t/1000,i]));
  for(const [i,t] of data.us.entries()){
    light.step(beltParcels(pixels.subarray(i*size,(i+1)*size),w,h,3),t/1000,i);
    const boxes=read(t/1e6),full=offline.step(boxes,t/1000,i);
    if(i%20===0||i===ref.frames-1){
      skipped.step(boxes,t/1000,i);
      assert.deepEqual(read(t/1e6,(row,ms)=>sparse.step(row,ms,index.get(ms))),full);
    }
  }
  assert.deepEqual(sparse.events,offline.events);
  return {file,expected:ref.windows.length,light:score(ref.windows,light.events),
    offline:score(ref.windows,offline.events),displayOnly:skipped.events.length,replayed:sparse.events.length};
}
if(require.main===module){
  assert.ok(process.argv[2],'Supply a directory with both videos and their analysis files');
  for(const [name,ref] of Object.entries(require('./parcel-passes.json')))
    console.log(JSON.stringify(audit(process.argv[2],name,ref)));
}
module.exports={score};
