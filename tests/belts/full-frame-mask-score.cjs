// Score a full-frame experiment with the same polygon raster and IoU as Studio's audit.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {decode} = require('./mask-coverage.cjs');
const {assess, checks} = require('./parcel-release.cjs');
const {countTouchingPairs, countMergeEvidence, touchingPairs} = require('../native/touching_pairs.cjs');
const [dataset, predictions, output, mode] = process.argv.slice(2);
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const names = read(path.join(dataset, 'names.json'));
const polygons = read(path.join(dataset, 'polygons.json'));
const rows = fs.readFileSync(predictions, 'utf8').trimEnd().split('\n').map(s => JSON.parse(s));
assert.equal(rows.length, names.length);
assert.equal(rows.length, polygons.length);

const pairs = {neither: 0, one: 0, both: 0};
const contactProfile = {};
const mergeEvidence = {oneMatched: {pairs: 0, sharedMask: 0}, neitherMatched: {pairs: 0, sharedMask: 0}};
function profileInstances(refs, detected) {
  const neighbors = refs.map(() => 0);
  for (const [a, b] of touchingPairs(refs)) {
    neighbors[a]++;
    neighbors[b]++;
  }
  for (const [i, pixels] of refs.entries()) {
    const area = pixels.length < 1024 ? 'under1024' : 'atLeast1024';
    const contact = ['isolated', 'oneNeighbor', 'multipleNeighbors'][Math.min(2, neighbors[i])];
    const group = (contactProfile[area] ??= {});
    const row = (group[contact] ??= {labels: 0, matched: 0});
    row.labels++;
    if (detected[i]) row.matched++;
  }
}
const frames = rows.map(({image, runs}, i) => {
  assert.equal(image, names[i]);
  const {masks} = decode(runs);
  const refs = polygons[i].map(raster);
  const detected = refs.map(() => false);
  const mask = evaluate(refs, masks, detected);
  if (mode === '--pairs') countTouchingPairs(refs, detected, pairs);
  if (mode === '--merges') countMergeEvidence(refs, masks, detected, mergeEvidence);
  if (mode === '--contact-profile') profileInstances(refs, detected);
  return {image, expected:refs.length, mask};
});
const metrics = assess(frames);
const hits = frames.flatMap(row => row.mask.filter(iou => iou >= .5));
const meanMatchedIoU = hits.length ? hits.reduce((a,b) => a+b, 0) / hits.length : null;
fs.writeFileSync(output, JSON.stringify({metrics, checks:checks(metrics), meanMatchedIoU, mergeEvidence: mode === '--merges' ? mergeEvidence : undefined, touchingPairs: mode === '--pairs' ? pairs : undefined, contactProfile: mode === '--contact-profile' ? contactProfile : undefined, frames})+'\n');
console.log(metrics);
