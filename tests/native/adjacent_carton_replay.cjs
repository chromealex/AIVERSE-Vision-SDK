// Look for a distinct model mask beside a carton located by both detectors.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {decode} = require('../belts/mask-coverage.cjs');
const width = 304;

function adjacentCartons(original, proposals, witnessRuns) {
  const {owner, masks} = decode(original);
  const model = decode(proposals).masks;
  const anchorBand = new Uint8Array(owner.length);
  const witness = witnessRuns && decode(witnessRuns);
  const unoccupied = [];
  for (const [i, mask] of model.entries()) {
    const overlaps = new Map();
    for (const pixel of mask) {
      const id = owner[pixel];
      if (id) overlaps.set(id, (overlaps.get(id) || 0) + 1);
    }
    if (mask.size && !overlaps.size) unoccupied.push(i);
    for (const [id, overlap] of overlaps) {
      const anchor = masks[id - 1];
      if (overlap < .65 * (anchor.size + mask.size - overlap)) continue;
      for (const pixel of anchor) {
        const x = pixel % width, y = Math.floor(pixel / width);
        for (let row = Math.max(0, y-2); row <= Math.min(width-1, y+2); row++) {
          anchorBand.fill(1, row*width + Math.max(0, x-2), row*width + Math.min(width, x+3));
        }
      }
    }
  }
  return original.concat(unoccupied.filter(i => {
    const candidate = model[i];
    let near = false;
    const overlaps = new Map();
    for (const pixel of candidate) {
      if (anchorBand[pixel]) near = true;
      const id = witness?.owner[pixel];
      if (id) overlaps.set(id, (overlaps.get(id) || 0) + 1);
    }
    if (!near || !witness) return near;
    for (const [id, overlap] of overlaps) {
      if (overlap >= .65 * (candidate.size + witness.masks[id-1].size - overlap)) return true;
    }
    return false;
  }).map(i => proposals[i]));
}

if (require.main === module) {
  const read = path => fs.readFileSync(path, 'utf8').trimEnd().split('\n').map(line => JSON.parse(line));
  const baseline = read(process.argv[2]), candidates = read(process.argv[3]);
  const witness = process.argv[4] && read(process.argv[4]);
  if (witness) assert.equal(witness.length, baseline.length);
  assert.equal(baseline.length, candidates.length);
  for (const [i, row] of baseline.entries()) {
    assert.equal(row.image, candidates[i].image);
    if (witness) assert.equal(row.image, witness[i].image);
    console.log(JSON.stringify({image:row.image, runs:adjacentCartons(row.runs, candidates[i].runs, witness?.[i].runs)}));
  }
}
module.exports = {adjacentCartons};
