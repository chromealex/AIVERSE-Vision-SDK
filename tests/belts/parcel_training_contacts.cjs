// Inspect unique Package-Seg training stems with the evaluation raster and contact rule.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {decode} = require('./mask-coverage.cjs');
const {touchingPairs} = require('../native/touching_pairs.cjs');

function describe(name, references, prediction) {
  const pairs = touchingPairs(references);
  const smallPairs = pairs.filter(([a,b]) => Math.min(references[a].length, references[b].length) < 1024);
  const record = {name, parcels: references.length, pairs: pairs.length, smallPairs: smallPairs.length,
    touchingParcels: new Set(pairs.flat()).size};
  if (prediction) {
    assert.equal(prediction.image, name);
    const found = references.map(() => false);
    evaluate(references, decode(prediction.runs).masks, found);
    const resolved = ([a,b]) => found[a] && found[b];
    record.completePairs = pairs.filter(resolved).length;
    record.completeSmallPairs = smallPairs.filter(resolved).length;
  }
  return record;
}

const root = process.argv[2];
function trainingRecords(root) {
  const photos = fs.readdirSync(path.join(root, 'images/train')).filter(n => n.endsWith('.jpg')).sort();
  const stems = new Set();
  const records = [];
  for (const name of photos) {
    const stem = name.split('.rf.')[0];
    if (stems.has(stem)) continue;
    stems.add(stem);
    const label = fs.readFileSync(path.join(root, 'labels/train', name.replace(/\.jpg$/, '.txt')), 'utf8');
    const references = label.split(/\r?\n/).filter(line => line.trim()).map(line => {
      const [category, ...coords] = line.trim().split(/\s+/).map(Number);
      assert.ok(category === 0 && coords.length >= 6 && coords.length % 2 === 0);
      assert.ok(coords.every(v => Number.isFinite(v) && v >= 0 && v <= 1));
      return raster(coords.map(v => v * 304));
    });
    records.push(describe(name, references));
  }
  return records;
}

if (process.argv[3] === '--prepared') {
  const load = name => JSON.parse(fs.readFileSync(path.join(root, name), 'utf8'));
  const names = load('names.json'), polygons = load('polygons.json');
  assert.equal(names.length, polygons.length);
  assert.equal(new Set(names).size, names.length);
  const predictions = process.argv[4] && fs.readFileSync(process.argv[4], 'utf8').trimEnd().split('\n').map(JSON.parse);
  if (predictions) assert.equal(predictions.length, names.length);
  console.log(JSON.stringify(names.map((name,i) => describe(name, polygons[i].map(raster), predictions?.[i]))));
} else {
  assert.equal(process.argv.length, 3, 'Expected a training directory or a prepared split with --prepared');
  console.log(JSON.stringify(trainingRecords(root)));
}
