// Recompute instance assignments from mask pixels before comparing modes.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {audit}=require('./mask-coverage.cjs');
const {compare}=require('./mask-changes.cjs');
const {assess,checks}=require('./parcel-release.cjs');
const {clips}=require('./sorting-polygons.json');

function summarize(reports){
  const names=clips.flatMap(c=>Object.keys(c.frames).map(i=>c.file+'#'+i));
  const outlines=clips.flatMap(c=>Object.values(c.frames));
  const modes={};
  for(const key of ['single','multi','base','zoom']){
    const report=reports[key];
    const {groups,separation}=audit(names,outlines,report);
    const metrics=assess(report.frames);
    const perClip=Object.fromEntries(clips.map(c=>[c.file,assess(
      report.frames.filter(r=>r.image.startsWith(c.file+'#')))]));
    modes[key]={metrics,perClip,groups,separation,
      gates:{...checks(metrics),emptyBelts:null},
      missed:report.frames.filter(f=>f.detected.includes(false)).map(f=>({
        image:f.image,labels:f.detected.flatMap((ok,i)=>ok?[]:[i+1])}))};
  }
  const delta=compare(names,outlines,reports.base,reports.zoom);
  return {modes,delta,limitations:[
    'Two clips from the same sorting setup. No unseen-camera claim.',
    'Approximate visible outlines, especially at occlusions and image borders.',
    'The sample has no empty frames. Unmatched predictions may be localization errors.',
    'Single and multi use the browser models on the same 304-pixel inputs. Base and zoom use offline DINOv2.'
  ]};
}
module.exports={summarize};
if(require.main===module){
  const [folder,output]=process.argv.slice(2);
  const reports=Object.fromEntries(['single','multi','base','zoom'].map(k=>[k,
    JSON.parse(fs.readFileSync(path.join(folder,k+'-mask.json'),'utf8'))]));
  const result=summarize(reports);
  fs.writeFileSync(output,JSON.stringify(result,null,2)+'\n');
  for(const [name,{metrics:m}] of Object.entries(result.modes))
    console.log(name,m.matches,'of',m.labels,'matched,',m.falsePositives,'unmatched,',m.missed,'missed');
}
