// Reference-only analysis of supplementary masks on the same ordered frames.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {decode} = require('../belts/mask-coverage.cjs');
const {raster, evaluate} = require('../belts/mask-metrics.cjs');

function describe(mask, refs, previouslyFound) {
  const overlap = refs.map((pixels, label) => {
    const inside = pixels.filter(pixel => mask.has(pixel));
    return {label, inside, iou:inside.length / (mask.size + pixels.length - inside.length),
      coverage:inside.length / pixels.length};
  }).filter(item => item.inside.length).sort((a,b) => b.iou - a.iou);
  const annotated = new Set(overlap.flatMap(item => item.inside));
  const best = overlap[0];
  return {annotatedFraction:annotated.size / mask.size, bestLabel:best?.label ?? null,
    bestIoU:best?.iou ?? 0, referenceCoverage:best?.coverage ?? 0,
    onPreviouslyMatchedLabel:best ? previouslyFound[best.label] : false};
}

const [directory, baselinePath, combinedPath] = process.argv.slice(2);
const read = file => JSON.parse(fs.readFileSync(path.join(directory, file)));
const rows = file => fs.readFileSync(file, 'utf8').trimEnd().split('\n').map(s => JSON.parse(s));
const names = read('names.json'), labels = read('polygons.json');
const originals = rows(baselinePath), combined = rows(combinedPath);
for (const list of [labels, originals, combined]) assert.equal(list.length, names.length);
const errors = [];
let matched = 0, nativeLost = 0;
for (const [i, image] of names.entries()) {
  const base = originals[i], row = combined[i];
  assert.equal(base.image, image);
  assert.equal(row.image, image);
  assert.deepEqual(row.runs.slice(0, base.runs.length), base.runs);
  if (base.runs.length === row.runs.length) continue;
  const refs = labels[i].map(raster), found = refs.map(() => false);
  const masks = decode(row.runs).masks, count = base.runs.length;
  const before = evaluate(refs, masks.slice(0, count), found);
  const scores = evaluate(refs, masks);
  nativeLost += before.filter((score, j) => score >= .5 && scores[j] < .5).length;
  for (let j = count; j < masks.length; j++) {
    if (scores[j] >= .5) matched++;
    else errors.push({image, instance:j, ...describe(masks[j], refs, found)});
  }
}
console.log(JSON.stringify({matched, nativeLost, errors}, null, 2));
