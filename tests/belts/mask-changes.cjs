// Compare the same physical labels across two runs, including offsetting regressions.
const fs=require('node:fs'),path=require('node:path');
const {audit}=require('./mask-coverage.cjs');
// Compare physical label pairs even when proposal order changes or one
// formerly merged pair disappears as another is introduced on the same frame.
function pairCounts(frame){
  const counts=new Map();
  for(const {labels} of frame.mixed){
    for(let i=0;i<labels.length;i++)for(let j=i+1;j<labels.length;j++){
      const key=labels[i][0]+','+labels[j][0];
      counts.set(key,(counts.get(key)||0)+1);
    }
  }
  // Keep the same pair identity across the 20% composition boundary.
  for(const {main,small} of frame.absorbed){
    const key=Math.min(main,small)+','+Math.max(main,small);
    counts.set(key,(counts.get(key)||0)+1);
  }
  return counts;
}
function compare(names,polygons,before,after) {
  const a=audit(names,polygons,before),b=audit(names,polygons,after);
  const changes=[],groups={};
  let addedMixedPairs=0,addedFragments=0;
  let addedUnmatched=0,removedUnmatched=0,countImproved=0,countWorse=0;
  for(let i=0;i<names.length;i++) {
    const prev=before.frames[i],next=after.frames[i];
    const previous=pairCounts(a.frames[i]),mixedPairs=[];
    for(const [key,n] of pairCounts(b.frames[i])){
      const added=n-(previous.get(key)||0);
      if(added>0){
        mixedPairs.push({labels:key.split(',').map(Number),added});
        addedMixedPairs+=added;
      }
    }
    const parts=new Map(a.frames[i].fragments.map(f=>[f.label,f.pieces.length]));
    const fragments=[];
    for(const {label,pieces} of b.frames[i].fragments){
      const added=pieces.length-(parts.get(label)??1);
      if(added>0){
        fragments.push({label,added});
        addedFragments+=added;
      }
    }
    const gained=[],lost=[];
    for(const [j,label] of a.frames[i].labels.entries()) {
      const was=label.outcome==='matched',now=b.frames[i].labels[j].outcome==='matched';
      const spacing=label.near?'near':'isolated';
      for(const key of ['all',spacing,label.size,label.size+'-'+spacing]){
        const row=groups[key]??={expected:0,retained:0,gained:0,lost:0,stillMissed:0};
        row.expected++;
        row[was?(now?'retained':'lost'):(now?'gained':'stillMissed')]++;
      }
      if(was!==now)(now?gained:lost).push(j);
    }
    const unmatchedDelta=next.runs.length-prev.runs.length-gained.length+lost.length;
    addedUnmatched+=Math.max(0,unmatchedDelta);
    removedUnmatched+=Math.max(0,-unmatchedDelta);
    const countErrorDelta=Math.abs(next.runs.length-next.expected)-Math.abs(prev.runs.length-prev.expected);
    countImproved+=Number(countErrorDelta<0);
    countWorse+=Number(countErrorDelta>0);
    if(mixedPairs.length||fragments.length||gained.length||lost.length||unmatchedDelta||countErrorDelta)
      changes.push({image:names[i],mixedPairs,fragments,gained,lost,unmatchedDelta,countErrorDelta});
  }
  const noRegression=!(addedMixedPairs||addedFragments||groups.all?.lost||addedUnmatched||countWorse);
  return {before:a.totals,after:b.totals,groups,addedMixedPairs,addedFragments,addedUnmatched,removedUnmatched,countImproved,countWorse,noRegression,changes};
}
module.exports={compare};
if(require.main===module) {
  const [dir,oldFile,newFile,output]=process.argv.slice(2);
  const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
  const report=compare(read(path.join(dir,'names.json')),read(path.join(dir,'polygons.json')),read(oldFile),read(newFile));
  fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
  const {changes,...summary}=report;
  console.log(JSON.stringify(summary));
  if(!report.noRegression)process.exitCode=1;
}
