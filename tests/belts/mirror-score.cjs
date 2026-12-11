// Compare the original Studio masks and supplemental model proposals on identical frames.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {decode} = require('./mask-coverage.cjs');
const {evaluate, raster} = require('./mask-metrics.cjs');
const [dataset, baseline, proposals, ...cutoffs] = process.argv.slice(2);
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
    evaluate(refs, masks, detected);
    result.expected += refs.length;
    result.originalHits += previous.filter(Boolean).length;
    result.originalFalse += original.length - previous.filter(Boolean).length;
    result.added += masks.length - original.length;
    result.gained += detected.filter((hit, j) => hit && !previous[j]).length;
    result.lost += previous.filter((hit, j) => hit && !detected[j]).length;
  }
}
console.log(JSON.stringify(totals, null, 2));
