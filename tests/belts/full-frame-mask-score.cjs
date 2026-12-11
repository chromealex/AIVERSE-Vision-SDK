// Score a full-frame experiment with the same polygon raster and IoU as Studio's audit.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {decode} = require('./mask-coverage.cjs');
const {assess, checks} = require('./parcel-release.cjs');
const {countTouchingPairs, countMergeEvidence, touchingPairs, coversBoth} = require('../native/touching_pairs.cjs');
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
const contactMisses = {matched:0, sharedMask:0, noOverlap:0, belowPointOne:0,
  partialOverlap:0, nearThreshold:0, eligibleButUnassigned:0};

function profileContactMisses(refs, masks, detected) {
  const pairs = touchingPairs(refs);
  const regions = refs.map(pixels => new Set(pixels));
  const shared = new Set();
  for (const [a,b] of pairs) {
    if ((!detected[a] || !detected[b]) &&
        masks.some(mask => coversBoth(mask,regions[a],regions[b]))) {
      shared.add(a);
      shared.add(b);
    }
  }
  for (const i of new Set(pairs.flat())) {
    if (detected[i]) { contactMisses.matched++; continue; }
    if (shared.has(i)) { contactMisses.sharedMask++; continue; }
    let best = 0;
    for (const mask of masks) {
      let intersection = 0;
      for (const pixel of regions[i]) if (mask.has(pixel)) intersection++;
      if (intersection) best = Math.max(best, intersection / (regions[i].size + mask.size - intersection));
    }
    if (best === 0) contactMisses.noOverlap++;
    else if (best < .1) contactMisses.belowPointOne++;
    else if (best < .4) contactMisses.partialOverlap++;
    else if (best < .5) contactMisses.nearThreshold++;
    else contactMisses.eligibleButUnassigned++;
  }
}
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
  if (mode === '--contact-misses') profileContactMisses(refs, masks, detected);
  if (mode === '--merges') countMergeEvidence(refs, masks, detected, mergeEvidence);
  if (mode === '--contact-profile') profileInstances(refs, detected);
  return {image, expected:refs.length, mask};
});
const metrics = assess(frames);
const hits = frames.flatMap(row => row.mask.filter(iou => iou >= .5));
const meanMatchedIoU = hits.length ? hits.reduce((a,b) => a+b, 0) / hits.length : null;
fs.writeFileSync(output, JSON.stringify({metrics, checks:checks(metrics), meanMatchedIoU, contactMisses: mode === '--contact-misses' ? contactMisses : undefined, mergeEvidence: mode === '--merges' ? mergeEvidence : undefined, touchingPairs: mode === '--pairs' ? pairs : undefined, contactProfile: mode === '--contact-profile' ? contactProfile : undefined, frames})+'\n');
console.log(metrics);
