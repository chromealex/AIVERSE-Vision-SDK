// Offline comparison of raw counts and a causal 200 ms count window.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {parcelAnalysis} = require('../../warehouse/parcel-analysis.js');
const sorting = require('./sorting-demo-reference.json');
const conveyor = require('./parcel-passes.json')['cartons.mp4'];

function medianCounts(us, counts) {
  let first = 0;
  return counts.map((_, i) => {
    while (us[first] <= us[i] - 200000) first++;
    const window = counts.slice(first, i+1).sort((a,b) => a-b);
    // For an even window use the lower middle count, keeping the display integral.
    return window[(window.length-1) >> 1];
  });
}

function summarize(counts, labels) {
  let exact = 0, under = 0, over = 0, total = 0;
  for (const [index, reference] of labels) {
    const error = counts[index] - reference;
    if (error === 0) exact++;
    else if (error < 0) under++;
    else over++;
    total += Math.abs(error);
  }
  return {exact, under, over, meanAbsoluteError:total / labels.length,
    changes:counts.slice(1).filter((value,i) => value !== counts[i]).length};
}

if (require.main === module) {
  for (const file of process.argv.slice(2)) {
    const data = JSON.parse(fs.readFileSync(file, 'utf8'));
    const isSorting = data.sha256 === sorting.sha256;
    parcelAnalysis(data, isSorting ? sorting.sha256 : conveyor.sha256);
    assert.equal(data.frames.length, isSorting ? sorting.inventory.frames : conveyor.frames);
    const counts = data.frames.map(boxes => boxes.length);
    // video-calibration.cjs samples this 50 Hz conveyor with FFmpeg fps=1.
    const labels = isSorting ? counts.map((_,i) => [i,sorting.inventory.cartons])
      : require('./cartons-reference.json').map((boxes,i) => [24+50*i,boxes.length]);
    console.log(JSON.stringify({file, labeled:labels.length, frames:counts.length,
      raw:summarize(counts,labels), median:summarize(medianCounts(data.us,counts),labels)}));
  }
}
module.exports = {medianCounts};
