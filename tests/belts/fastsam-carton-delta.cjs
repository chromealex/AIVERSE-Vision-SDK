// Score a fixed pair of proposal files, with annotations loaded only here.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {decode} = require('./mask-coverage.cjs');
const [dataset, results, destination] = process.argv.slice(2);
const load = name => JSON.parse(fs.readFileSync(path.join(dataset,name)));
const readPredictions = name => fs.readFileSync(path.join(results,name+'.jsonl'),'utf8').trimEnd().split('\n').map(JSON.parse);
const names = load('names.json');
const annotations = fs.existsSync(path.join(dataset,'cartons.json')) ? load('cartons.json') : null;
const polygons = annotations ? null : load('polygons.json');
const baseline = readPredictions('baseline'), combined = readPredictions('combined');
assert.equal((annotations || polygons).length, names.length);
assert.equal(baseline.length, names.length);
assert.equal(combined.length, names.length);
function references(i) {
    if (!annotations) return polygons[i].map(raster);
    const {file_name, width,height,instances} = annotations[i];
    assert.equal(file_name,names[i]);
    return instances.map(parts => {
        const points=new Set();
        for (const poly of parts) {
            for (const p of raster(poly.map((v,k) => Math.max(0,Math.min(304,v*304/(k%2?height:width)))))) points.add(p);
        }
        return [...points];
    });
}
const sums = {frames:names.length,annotations:0,baseline:0,combined:0,baseMatched:0,afterMatched:0,baseMatched75:0,
              afterMatched75:0,retained:0,lost:0,gained:0,added:0,addedMatched:0,baseIoUSum:0,afterIoUSum:0};
for (const [i,name] of names.entries()) {
    assert.equal(baseline[i].image,name);
    assert.equal(combined[i].image,name);
    const old = baseline[i].runs, all = combined[i].runs, truth = references(i);
    assert.deepEqual(old,all.slice(0,old.length));
    const a=truth.map(()=>false), b=truth.map(()=>false);
    const before = evaluate(truth,decode(old).masks,a), after=evaluate(truth,decode(all).masks,b);
    sums.annotations += truth.length; sums.baseline += old.length; sums.combined += all.length;
    sums.added += all.length-old.length; sums.addedMatched += after.slice(old.length).filter(q=>q>=.5).length;
    sums.baseMatched += a.filter(Boolean).length; sums.afterMatched += b.filter(Boolean).length;
    sums.baseMatched75 += before.filter(q=>q>=.75).length; sums.afterMatched75 += after.filter(q=>q>=.75).length;
    sums.baseIoUSum += before.reduce((s,v)=>s+v,0); sums.afterIoUSum += after.reduce((s,v)=>s+v,0);
    for(let j=0;j<a.length;j++){
        if(a[j]&&b[j]) sums.retained++;
        if(a[j]&&!b[j]) sums.lost++;
        if(!a[j]&&b[j]) sums.gained++;
    }
}
const metric = (matched,predicted,at75,iou) => ({
    predicted, matched, at75, fp:predicted-matched, missed:sums.annotations-matched,
    precision:predicted?matched/predicted:null, recall:sums.annotations?matched/sums.annotations:null,
    meanMatchedOrZeroIoU:predicted?iou/predicted:null
});
const report = {frames:sums.frames,annotations:sums.annotations,
    baseline:metric(sums.baseMatched,sums.baseline,sums.baseMatched75,sums.baseIoUSum),
    combined:metric(sums.afterMatched,sums.combined,sums.afterMatched75,sums.afterIoUSum),
    retained:sums.retained,lost:sums.lost,gained:sums.gained,added:sums.added,addedMatched:sums.addedMatched};
fs.writeFileSync(destination,JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
