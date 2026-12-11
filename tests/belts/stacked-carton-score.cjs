// Score every labelled carton in full frames from the fixed LSCD validation sample.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {multiSizeParcelBoxes, parcelMasks} = require('./dense-model.cjs');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {assess} = require('./parcel-release.cjs');

const {decode} = require('./mask-coverage.cjs');
const [input, output, predictions, format] = process.argv.slice(2);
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
  return {image, expected: truth.length, mask: evaluate(truth,masks)};
});
const metrics = assess(frames);
fs.writeFileSync(output, JSON.stringify({metrics,frames}, null, 2)+'\n');
console.log(metrics);
