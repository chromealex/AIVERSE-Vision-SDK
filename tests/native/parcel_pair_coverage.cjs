// Reference-only diagnostic for paired inputs. Never used by inference.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {raster, evaluate} = require('../belts/mask-metrics.cjs');
const {decode} = require('../belts/mask-coverage.cjs');
const {touchingPairs} = require('./touching_pairs.cjs');

const args = process.argv.slice(2);
const disjoint = args[0] === '--disjoint';
if (disjoint) args.shift();
const [dataset, ...paths] = args;
assert.ok(paths.length >= 2, 'Supply a baseline followed by candidate replays');
const names = JSON.parse(fs.readFileSync(path.join(dataset, 'names.json')));
const annotations = JSON.parse(fs.readFileSync(path.join(dataset, 'polygons.json')));
const replays = paths.map(file => fs.readFileSync(file, 'utf8').trimEnd().split('\n').map(line => JSON.parse(line)));
assert.equal(names.length, annotations.length);
for (const replay of replays) assert.equal(replay.length, names.length);

const totals = paths.map(() => ({matched:0, unmatched:0, completePairs:0,
  extraLabels:0, lostLabels:0, extraPairs:0, recoveredFromNeither:0, lostPairs:0, complementPairs:0}));
let pairs = 0;
for (const [i, name] of names.entries()) {
  const refs = annotations[i].map(raster);
  const neighbors = touchingPairs(refs);
  pairs += neighbors.length;
  let baseline, original;
  for (const [j, replay] of replays.entries()) {
    const row = replay[i];
    assert.equal(row.image, name);
    const found = refs.map(() => false);
    const decoded = decode(row.runs);
    if (j === 0) original = decoded;
    let masks = decoded.masks;
    if (disjoint && j > 0) {
      masks = [...original.masks];
      for (const candidate of decoded.masks) {
        if (candidate.size && !Array.from(candidate).some(p => original.owner[p])) masks.push(candidate);
      }
    }
    evaluate(refs, masks, found);
    if (j === 0) baseline = found;
    const t = totals[j];
    const hits = found.filter(Boolean).length;
    t.matched += hits;
    t.unmatched += masks.length - hits;
    for (const [k, hit] of found.entries()) {
      if (hit && !baseline[k]) t.extraLabels++;
      if (!hit && baseline[k]) t.lostLabels++;
    }
    for (const [a,b] of neighbors) {
      const both = found[a] && found[b], prior = baseline[a] && baseline[b];
      if (both) t.completePairs++;
      if (both && !prior) t.extraPairs++;
      if (both && !baseline[a] && !baseline[b]) t.recoveredFromNeither++;
      if (!both && prior) t.lostPairs++;
      if (!both && !prior && (baseline[a] || found[a]) && (baseline[b] || found[b])) t.complementPairs++;
    }
  }
}
console.log(JSON.stringify({disjoint, frames:names.length, pairs, replays:totals.map((t,i) => ({file:paths[i], ...t}))}, null, 2));
