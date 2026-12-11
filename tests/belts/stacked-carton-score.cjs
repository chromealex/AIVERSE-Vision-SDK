// Score every labelled carton in full frames from the fixed LSCD validation sample.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {multiSizeParcelBoxes, parcelMasks} = require('./dense-model.cjs');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {assess} = require('./parcel-release.cjs');

const {decode, mixedMasks} = require('./mask-coverage.cjs');
const {countTouchingPairs} = require('../native/touching_pairs.cjs');
const args = process.argv.slice(2);
const separation = args[args.length-1] === '--separation';
if (separation) args.pop();
const [input, output, predictions, format] = args;
assert.ok(args.length >= 2 && args.length <= 4);
const pairs = {both:0, one:0, neither:0};
// Bins use the visible annotation footprint on the fixed 304-square scoring grid.
const byArea = {below1pct:{labels:0, matches:0}, from1to5pct:{labels:0, matches:0}, atLeast5pct:{labels:0, matches:0}};
const errors = {mixedMasks:0, absorbedNeighbours:0, fragmentedReferences:0};
const rows = predictions ? fs.readFileSync(predictions,'utf8').trimEnd().split('\n').map(line => JSON.parse(line)) : null;
assert.ok(!format || (predictions && format === '--native'));
function nativeMasks(row) {
  const masks = row.objects.map(() => new Set());
  let end = 0;
  for (const [start, length, owner] of row.maskRuns) {
    assert.ok(Number.isInteger(owner) && owner > 0 && owner <= masks.length);
    assert.ok(Number.isInteger(start) && start >= end && Number.isInteger(length) && length > 0);
    end = start + length;
    assert.ok(end <= side*side);
    for (let p = start; p < end; p++) masks[owner-1].add(p);
  }
  return masks;
}
const records = JSON.parse(fs.readFileSync(path.join(input,'cartons.json')));
const rgb = fs.readFileSync(path.join(input,'test.rgb'));
const side = 304, stride = side * side * 3;
assert.equal(rgb.length, stride * records.length);
if (rows) assert.equal(rows.length, records.length);
function studioMasks(pixels) {
  const boxes = multiSizeParcelBoxes(pixels,side,side,3);
  const owner = parcelMasks(pixels,side,side,boxes,3);
  const masks = boxes.map(() => new Set());
  for (let p = 0; p < owner.length; p++) {
    if (owner[p]) masks[owner[p]-1].add(p);
  }
  return masks;
}
const frames = records.map(({file_name:image, width, height, instances}, index) => {
  const pixels = rgb.subarray(index*stride,(index+1)*stride);
  let masks;
  if (format === '--native') masks = nativeMasks(rows[index]);
  else if (rows) {
    assert.equal(rows[index].image, image);
    masks = decode(rows[index].runs).masks;
  } else masks = studioMasks(pixels);
  const truth = instances.map(parts => {
    const union = new Set();
    for (const polygon of parts) {
      const scaled = polygon.map((value,i) => Math.max(0, Math.min(side,value*side/(i%2 ? height : width))));
      for (const p of raster(scaled)) union.add(p);
    }
    return [...union];
  });
  const detected = truth.map(()=>false);
  const mask = evaluate(truth, masks, detected);
  for (const [i, pixels] of truth.entries()) {
    const fraction = pixels.length / (side * side);
    const bin = fraction < .01 ? byArea.below1pct : fraction < .05 ? byArea.from1to5pct : byArea.atLeast5pct;
    bin.labels++;
    if (detected[i]) bin.matches++;
  }
  if (separation) {
    countTouchingPairs(truth, detected, pairs);
    const absorbed = [], fragments = [];
    errors.mixedMasks += mixedMasks(truth, masks, mask, {absorbed, fragments}).length;
    errors.absorbedNeighbours += absorbed.length;
    errors.fragmentedReferences += fragments.length;
  }
  return {image, expected: truth.length, mask};
});
const metrics = assess(frames);
fs.writeFileSync(output, JSON.stringify({metrics,byArea,frames,...(separation ? {pairs,errors} : {})}, null, 2)+'\n');
console.log(metrics);
if (separation) console.log({pairs, errors});
