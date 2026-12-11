// Score visible instance masks on the three fixed review frames of sorting-3s.mp4.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const reference = require('./sorting-demo-reference.json');
const {parcelAnalysis} = require('../../warehouse/parcel-analysis.js');
const {decode} = require('./mask-coverage.cjs');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {assess} = require('./parcel-release.cjs');

const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const read = parcelAnalysis(report, reference.sha256);
assert.equal(read.method, 'instance-masks');
assert.equal(report.frames.length, 90);
const comparison = process.argv[3] && JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const other = comparison && parcelAnalysis(comparison, reference.sha256);
if (other) {
  assert.equal(other.method, 'instance-masks');
  assert.deepEqual(comparison.us, report.us);
}
const jointlyDetected = [], agreementFrames = [];
// Compute agreement before reading the manual masks. Keep each prediction's
// index so a shared background error is distinguishable from a missed carton.
const overlapByFrame = other && report.masks.map((runs, i) => {
  const secondary = decode(comparison.masks[i]).masks;
  return evaluate(secondary.map(pixels => [...pixels]), decode(runs).masks);
});
function scoreFrame({index, polygons}, compare = false) {
  const time = report.us[index] / 1e6;
  const {masks} = decode(read(time).map(box => box.runs));
  const truth = polygons.map(raster);
  const detected = truth.map(() => false);
  const mask = evaluate(truth, masks, detected);
  const frame = {image: String(index), expected: polygons.length, mask};
  if (compare && other) {
    const secondary = decode(other(time).map(box => box.runs)).masks;
    const secondaryHits = truth.map(() => false);
    evaluate(truth, secondary, secondaryHits);
    jointlyDetected.push({index, both: detected.filter((hit, i) => hit && secondaryHits[i]).length,
      either: detected.filter((hit, i) => hit || secondaryHits[i]).length});
    // One-to-one agreement between predictions is computed without reference labels.
    const overlap = overlapByFrame[index];
    const confirmed = masks.filter((_, i) => overlap[i] >= .50);
    agreementFrames.push({...frame, mask: evaluate(truth, confirmed)});
  }
  return frame;
}
const frames = reference.frames.map(frame => scoreFrame(frame, true));
function inventoryCounts(counts) {
  const {frames: expectedFrames, cartons} = reference.inventory;
  assert.equal(counts.length, expectedFrames);
  let exact = 0, under = 0, over = 0, totalError = 0, changes = 0;
  let previous, streak = 0, longestError = 0;
  for (const count of counts) {
    if (count < cartons) under++;
    else if (count > cartons) over++;
    else exact++;
    totalError += Math.abs(count - cartons);
    if (previous !== undefined && count !== previous) changes++;
    previous = count;
    streak = count === cartons ? 0 : streak + 1;
    longestError = Math.max(longestError, streak);
  }
  return {frames: expectedFrames, exact, under, over, meanAbsoluteError:totalError / expectedFrames,
    changes, longestError};
}

const result = {metrics: assess(frames), frames, inventory:inventoryCounts(report.frames.map(boxes => boxes.length))};
// Selected after inspecting count errors. Keep these out of the original
// three-frame benchmark and out of any independent evaluation.
result.errorReview = reference.errorReview.map(ref => {
  const frame = scoreFrame(ref);
  const diagnosis = {index:ref.index, visible:frame.expected, predictions:frame.mask.length,
    matched:frame.mask.filter(iou => iou >= .5).length, maskIoUs:frame.mask};
  if (other) {
    diagnosis.agreementIoUs = overlapByFrame[ref.index];
    const surviving = decode(report.masks[ref.index]).masks.filter((_, i) => diagnosis.agreementIoUs[i] >= .5);
    diagnosis.retainedMatches = evaluate(ref.polygons.map(raster), surviving).filter(iou => iou >= .5).length;
    diagnosis.retainedUnmatched = surviving.length - diagnosis.retainedMatches;
  }
  return diagnosis;
});
if (other) Object.assign(result, {comparisonInventory:inventoryCounts(comparison.frames.map(boxes => boxes.length)), jointlyDetected,
  agreementInventory:inventoryCounts(overlapByFrame.map(row => row.filter(iou => iou >= .5).length)),
  agreement: assess(agreementFrames)});
console.log(JSON.stringify(result, null, 2));
