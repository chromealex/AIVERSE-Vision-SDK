// Attribute missed ground-truth instances with the same mask matcher as the SDK.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {raster, evaluate} = require('../belts/mask-metrics.cjs');
const [dataset, traces, predictions] = process.argv.slice(2);
const rows = file => fs.readFileSync(file, 'utf8').trimEnd().split('\n').map(line => JSON.parse(line));
const polygons = JSON.parse(fs.readFileSync(path.join(dataset, 'polygons.json')));
const traced = rows(traces), outputs = rows(predictions);
assert.equal(traced.length, polygons.length);
assert.equal(outputs.length, polygons.length);

function bounds(pixels) {
    let l=304, t=304, r=0, b=0;
    for (const p of pixels) {
        const x=p%304, y=Math.floor(p/304);
        l=Math.min(l,x); t=Math.min(t,y); r=Math.max(r,x+1); b=Math.max(b,y+1);
    }
    assert.ok(r>l && b>t);
    return [l,t,r-l,b-t];
}
function aligned([x,y,w,h], [a,b,c,d]) {
    const intersection = Math.max(0, Math.min(x+w,a+c)-Math.max(x,a)) *
        Math.max(0, Math.min(y+h,b+d)-Math.max(y,b));
    return intersection/(w*h+c*d-intersection) >= .5;
}
const totals = {frames:polygons.length, labels:0, emptyReferenceRaster:0, maskMatched:0, noAlignedDenseCandidate:0, lostAlignmentDuringSuppression:0,
    frameRejectedWithProposal:0, noAlignedRetainedBox:0, retainedBoxWithoutMaskMatch:0};
for (const [i, frame] of outputs.entries()) {
    const trace = traced[i];
    const references=polygons[i].map(raster), found=references.map(()=>false);
    const masks=frame.objects.map(()=>new Set());
    let end=0;
    for (const [start,length,id] of frame.maskRuns) {
        assert.ok(start>=end && length>0 && start+length<=304*304 && id>0 && id<=masks.length);
        end=start+length;
        for(let p=start;p<end;p++) masks[id-1].add(p);
    }
    assert.ok(trace.acceptedFrame || frame.objects.length===0);
    for(const box of frame.objects) assert.ok(trace.proposals.some(p=>p.every((v,k)=>v===box[k])));
    evaluate(references,masks,found);
    for (const [j, ref] of references.entries()) {
        totals.labels++;
        if (found[j]) { totals.maskMatched++; continue; }
        if (!ref.length) { totals.emptyReferenceRaster++; continue; }
        const target=bounds(ref);
        if (!trace.beforeSuppression.some(box=>aligned(target,box))) totals.noAlignedDenseCandidate++;
        else if (!trace.proposals.some(box=>aligned(target,box))) totals.lostAlignmentDuringSuppression++;
        else if (!trace.acceptedFrame) totals.frameRejectedWithProposal++;
        else if (!frame.objects.some(box=>aligned(target,box))) totals.noAlignedRetainedBox++;
        else totals.retainedBoxWithoutMaskMatch++;
    }
}
console.log(JSON.stringify(totals,null,2));
