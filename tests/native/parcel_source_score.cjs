// Reweight Package-Seg augmentations and compare native replays on the same sources.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {nativeMaskSets} = require('./native_mask_sets.cjs');
const {touchingPairs} = require('./touching_pairs.cjs');
const {raster, evaluate} = require('../belts/mask-metrics.cjs');
const [dataset, ...paths] = process.argv.slice(2);
assert.ok(paths.length, 'Provide a prepared Package-Seg dataset and at least one native replay');
const read = file => JSON.parse(fs.readFileSync(path.join(dataset,file),'utf8'));
const names = read('names.json'), polygons = read('polygons.json');
assert.equal(new Set(names).size,names.length);
assert.equal(polygons.length,names.length);
const sources = names.map(name => {
  const match = /^images\/(?:test|val)\/([^/]+)\.rf\.[a-f0-9]+\.jpg$/.exec(name);
  assert.ok(match,'Unexpected Package-Seg path: '+name);
  return match[1];
});
const frequency = new Map();
for (const source of sources) frequency.set(source,1+(frequency.get(source)||0));
const replays = paths.map(file => {
  const rows = fs.readFileSync(file,'utf8').trimEnd().split('\n').map(line=>JSON.parse(line));
  assert.equal(rows.length,names.length);
  return rows;
});
const totals = paths.map(()=>({labels:0,matches:0,predictions:0,pairs:0,completePairs:0}));
const matchedBySource = paths.map(()=>new Map());
for (const [i, source] of sources.entries()) {
  const refs = polygons[i].map(raster), pairs = touchingPairs(refs), weight = 1/frequency.get(source);
  replays.forEach((rows,j) => {
    const masks = nativeMaskSets(rows[i]);
    const found = refs.map(()=>false);
    evaluate(refs,masks,found);
    const matches = found.filter(Boolean).length, total = totals[j];
    total.labels += weight*refs.length;
    total.matches += weight*matches;
    total.predictions += weight*masks.length;
    total.pairs += weight*pairs.length;
    total.completePairs += weight*pairs.filter(([a,b])=>found[a]&&found[b]).length;
    const counts = matchedBySource[j];
    counts.set(source,(counts.get(source)||0)+matches);
  });
}
const rate = (n,d) => d ? n/d : null;
const results = totals.map((t,j)=>{
  let improved=0, declined=0;
  for (const [source,n] of matchedBySource[j]) {
    const delta=n-matchedBySource[0].get(source);
    if (delta>0) improved++;
    if (delta<0) declined++;
  }
  return {file:paths[j],recall:rate(t.matches,t.labels),precision:rate(t.matches,t.predictions),
    touchingPairRecall:rate(t.completePairs,t.pairs),improvedSources:improved,declinedSources:declined};
});
console.log(JSON.stringify({images:names.length,sources:frequency.size,results},null,2));
