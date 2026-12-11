// Compare the original Studio masks and supplemental model proposals on identical frames.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {decode} = require('./mask-coverage.cjs');
const {evaluate, raster} = require('./mask-metrics.cjs');
const args = process.argv.slice(2);
const save = args.indexOf('--save-masks');
let output;
if (save >= 0) {
  assert.equal(save, 4, 'Saving masks requires one cutoff and an output path');
  assert.equal(args.length, 6);
  output = args.splice(save)[1];
}
const [dataset, baseline, proposals, ...cutoffs] = args;
assert.ok(cutoffs.length && cutoffs.every(c => Number(c) >= 0 && Number(c) <= 1));
const saved = [];
function encodeVisible(pixels) {
  const runs = [];
  let previous = -2;
  for (const p of pixels) {
    if (p === previous + 1 && p % 304) runs[runs.length - 1]++;
    else runs.push(p, 1);
    previous = p;
  }
  return runs;
}
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const names = read(path.join(dataset, 'names.json'));
const polygons = read(path.join(dataset, 'polygons.json'));
const frames = read(baseline).frames;
const rows = fs.readFileSync(proposals, 'utf8').trimEnd().split('\n').map(line => JSON.parse(line));
assert.equal(names.length, frames.length);
assert.equal(names.length, polygons.length);
assert.equal(names.length, rows.length);
const totals = cutoffs.map(Number).map(cutoff => ({
  cutoff, frames: frames.length, expected: 0, originalHits: 0, originalFalse: 0, added: 0, gained: 0, lost: 0
}));
for (const [i, frame] of frames.entries()) {
  assert.equal(frame.image, names[i]);
  assert.equal(rows[i].image, names[i]);
  const refs = polygons[i].map(raster);
  const original = decode(frame.runs).masks;
  const previous = refs.map(() => false);
  evaluate(refs, original, previous);
  const extra = rows[i].extra.map(({score, runs}) => ({score, mask: decode([runs]).masks[0]}));
  for (const result of totals) {
    const masks = [...original];
    for (const {score, mask} of extra) {
      if (score < result.cutoff || !mask.size) continue;
      const visible = new Set(mask);
      const duplicate = masks.some(existing => {
        let overlap = 0;
        for (const p of existing) if (visible.delete(p)) overlap++;
        return overlap > .2 * Math.min(mask.size, existing.size);
      });
      if (!duplicate && visible.size) masks.push(visible);
    }
    const detected = refs.map(() => false);
    const scores = evaluate(refs, masks, detected);
    if (output) {
      const runs = frame.runs.concat(masks.slice(original.length).map(encodeVisible));
      saved.push({image: frame.image, expected: refs.length, detected, mask: scores, runs});
    }
    result.expected += refs.length;
    result.originalHits += previous.filter(Boolean).length;
    result.originalFalse += original.length - previous.filter(Boolean).length;
    result.added += masks.length - original.length;
    result.gained += detected.filter((hit, j) => hit && !previous[j]).length;
    result.lost += previous.filter((hit, j) => hit && !detected[j]).length;
  }
}
if (output) {
  const [result] = totals;
  const matched = result.originalHits + result.gained - result.lost;
  const predicted = result.originalHits + result.originalFalse + result.added;
  const mask = {expected: result.expected, predicted, matched, unmatched: predicted - matched};
  fs.writeFileSync(output, JSON.stringify({summary: {mask}, frames: saved}));
}
console.log(JSON.stringify(totals, null, 2));
