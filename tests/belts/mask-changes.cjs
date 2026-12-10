// Compare the same physical labels across two runs, including offsetting regressions.
const fs=require('node:fs'),path=require('node:path');
const {audit}=require('./mask-coverage.cjs');
function compare(names,polygons,before,after) {
  const a=audit(names,polygons,before),b=audit(names,polygons,after);
  const changes=[],groups={};
  let addedUnmatched=0,removedUnmatched=0,countImproved=0,countWorse=0;
  for(let i=0;i<names.length;i++) {
    const prev=before.frames[i],next=after.frames[i];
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
    if(gained.length||lost.length||unmatchedDelta||countErrorDelta)
      changes.push({image:names[i],gained,lost,unmatchedDelta,countErrorDelta});
  }
  const noRegression=!(groups.all?.lost||addedUnmatched||countWorse);
  return {before:a.totals,after:b.totals,groups,addedUnmatched,removedUnmatched,countImproved,countWorse,noRegression,changes};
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
