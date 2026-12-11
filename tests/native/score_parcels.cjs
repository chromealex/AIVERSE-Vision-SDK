// Usage: node score_parcels.cjs dataset native-output.jsonl
// Pixel-centre rasterization and greedy mask assignment match the Studio evaluation.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {raster, evaluate} = require('../belts/mask-metrics.cjs');
const {countTouchingPairs, countMergeEvidence} = require('./touching_pairs.cjs');
const [dataset, results, mode] = process.argv.slice(2);
const polygons = JSON.parse(fs.readFileSync(path.join(dataset, 'polygons.json')));
const frames = fs.readFileSync(results, 'utf8').trim().split('\n').map(line => JSON.parse(line));
assert.equal(frames.length, polygons.length);
assert.ok(mode === undefined || mode === '--pairs' || mode === '--merges');
const merges = {oneMatched: {pairs: 0, sharedMask: 0}, neitherMatched: {pairs: 0, sharedMask: 0}};
const pairs = {neither: 0, one: 0, both: 0};
let expected = 0, predicted = 0, matched = 0, emptyMasks = 0;
for (const [i, frame] of frames.entries()) {
  const reference = polygons[i].map(raster);
  const items = frame.objects.map(() => new Set());
  let end = 0;
  for (const [offset, length, owner] of frame.maskRuns) {
    assert.ok(offset >= end && length > 0 && offset + length <= 304 * 304);
    assert.ok(Number.isInteger(owner) && owner >= 1 && owner <= items.length);
    end = offset + length;
    for (let p = offset; p < end; p++) items[owner - 1].add(p);
  }
  expected += reference.length;
  predicted += items.length;
  const detected = reference.map(() => false);
  matched += evaluate(reference, items, detected).filter(iou => iou >= .5).length;
  if (mode === '--pairs') countTouchingPairs(reference, detected, pairs);
  if (mode === '--merges') countMergeEvidence(reference, items, detected, merges);
  emptyMasks += items.filter(item => !item.size).length;
}
console.log(JSON.stringify({frames: frames.length, expected, predicted, matched,
  missed: expected - matched, unmatched: predicted - matched, emptyMasks, touchingPairs: mode === '--pairs' ? pairs : undefined,
  mergeEvidence: mode === '--merges' ? merges : undefined}));
