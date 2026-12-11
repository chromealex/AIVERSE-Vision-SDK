// Score a full-frame experiment with the same polygon raster and IoU as Studio's audit.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {decode} = require('./mask-coverage.cjs');
const {assess, checks} = require('./parcel-release.cjs');
const {countTouchingPairs} = require('../native/touching_pairs.cjs');
const [dataset, predictions, output, mode] = process.argv.slice(2);
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const names = read(path.join(dataset, 'names.json'));
const polygons = read(path.join(dataset, 'polygons.json'));
const rows = fs.readFileSync(predictions, 'utf8').trimEnd().split('\n').map(s => JSON.parse(s));
assert.equal(rows.length, names.length);
assert.equal(rows.length, polygons.length);

const pairs = {neither: 0, one: 0, both: 0};
const frames = rows.map(({image, runs}, i) => {
  assert.equal(image, names[i]);
  const {masks} = decode(runs);
  const refs = polygons[i].map(raster);
  const detected = refs.map(() => false);
  const mask = evaluate(refs, masks, detected);
  if (mode === '--pairs') countTouchingPairs(refs, detected, pairs);
  return {image, expected:refs.length, mask};
});
const metrics = assess(frames);
const hits = frames.flatMap(row => row.mask.filter(iou => iou >= .5));
const meanMatchedIoU = hits.length ? hits.reduce((a,b) => a+b, 0) / hits.length : null;
fs.writeFileSync(output, JSON.stringify({metrics, checks:checks(metrics), meanMatchedIoU, touchingPairs: mode === '--pairs' ? pairs : undefined, frames})+'\n');
console.log(metrics);
