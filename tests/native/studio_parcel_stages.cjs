// Identify which Studio pass emitted each mask in a saved multi-size replay.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {raster, evaluate} = require('../belts/mask-metrics.cjs');
const {decode} = require('../belts/mask-coverage.cjs');
const {touchingPairs} = require('./touching_pairs.cjs');

const files = ['dense-count','cluster-weights','cluster-boxes','mask-weights','parcel-masks',
  'dense-parcel-weights','parcel-quality-weights','carton-patch-weights','parcel-quality','dense-parcels'];
const source = files.map(file => fs.readFileSync(path.join(__dirname, '../../warehouse', file+'.js'), 'utf8')).join('\n');
const trace = new Function('module', source + `
  const provenance = new WeakMap();
  function record(run, stage, boxesArgument) {
    return function(...args) {
      const first = boxesArgument === undefined ? 0 : args[boxesArgument].length;
      const boxes = run(...args);
      for (const box of boxes.slice(first)) if (!provenance.has(box)) provenance.set(box, stage);
      return boxes;
    };
  }
  selectDenseParcels = record(selectDenseParcels, 'dense');
  addSurfaceParcels = record(addSurfaceParcels, 'surface', 0);
  restoreCartonPatches = record(restoreCartonPatches, 'patch', 4);
  restoreMirroredParcels = record(restoreMirroredParcels, 'mirror', 4);
  recoverPrintedPatches = record(recoverPrintedPatches, 'printedPatch', 1);
  recoverPrintGroup = record(recoverPrintGroup, 'printedGroup', 2);
  restorePrintedCartons = record(restorePrintedCartons, 'printed', 2);
  return rgb => {
    const boxes = multiSizeParcelBoxes(rgb, 304, 304, 3);
    return {stages:boxes.map(box => provenance.get(box) || 'coarse'),
      owner:parcelMasks(rgb, 304, 304, boxes, 3)};
  };
`)(undefined);

const [dataset, studioFile, nativeFile] = process.argv.slice(2);
const read = file => JSON.parse(fs.readFileSync(path.join(dataset, file)));
const rows = file => fs.readFileSync(file, 'utf8').trimEnd().split('\n').map(l => JSON.parse(l));
const names = read('names.json'), labels = read('polygons.json');
const studio = rows(studioFile), native = rows(nativeFile), totals = {};
const raw = fs.readFileSync(path.join(dataset, 'test.rgb')), bytes = 304*304*3;
assert.equal(raw.length, names.length * bytes);
for (const list of [studio, native, labels]) assert.equal(list.length, names.length);
for (const [i, image] of names.entries()) {
  assert.equal(image, studio[i].image);
  assert.equal(image, native[i].image);
  const {stages, owner} = trace(raw.subarray(i*bytes, (i+1)*bytes));
  const decoded = decode(studio[i].runs);
  assert.equal(stages.length, decoded.masks.length);
  assert.equal(owner.length, decoded.owner.length);
  for (let k=0; k<owner.length; k++) assert.equal(owner[k], decoded.owner[k], image);
  const refs = labels[i].map(raster), found = refs.map(() => false);
  evaluate(refs, decode(native[i].runs).masks, found);
  const pairs = touchingPairs(refs);
  for (const stage of new Set(stages)) {
    const subset = decoded.masks.filter((_, j) => stages[j] === stage);
    const hits = refs.map(() => false);
    evaluate(refs, subset, hits);
    const t = totals[stage] ??= {predicted:0, matched:0, missedByNative:0, completeWithoutOtherPasses:0};
    t.predicted += subset.length;
    t.matched += hits.filter(Boolean).length;
    t.missedByNative += hits.filter((hit,j) => hit && !found[j]).length;
    t.completeWithoutOtherPasses += pairs.filter(([a,b]) => hits[a] && hits[b]).length;
  }
}
console.log(JSON.stringify(totals, null, 2));
