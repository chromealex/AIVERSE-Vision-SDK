// Admit adjacent new instances when each agrees across two model replays.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {decode} = require('../belts/mask-coverage.cjs');
const {touchingPairs} = require('./touching_pairs.cjs');

function pairedCartons(original, proposals, otherView) {
  const {owner} = decode(original);
  const witness = decode(otherView);
  const candidates = [];
  for (const [index, mask] of decode(proposals).masks.entries()) {
    const overlaps = new Map();
    let occupied = false;
    for (const pixel of mask) {
      if (owner[pixel]) {
        occupied = true;
        break;
      }
      const id = witness.owner[pixel];
      if (id) overlaps.set(id, (overlaps.get(id) || 0) + 1);
    }
    if (occupied) continue;
    for (const [id, overlap] of overlaps) {
      const union = mask.size + witness.masks[id-1].size - overlap;
      if (overlap >= .65 * union) {
        candidates.push({mask, index});
        break;
      }
    }
  }
  const adjacent = new Set(touchingPairs(candidates.map(c => c.mask)).flat());
  return original.concat(candidates.filter((_, i) => adjacent.has(i)).map(c => proposals[c.index]));
}

if (require.main === module) {
  const inputs = process.argv.slice(2).map(p => fs.readFileSync(p, 'utf8').trimEnd().split('\n').map(l => JSON.parse(l)));
  assert.equal(inputs.length, 3);
  const [base, model, witness] = inputs;
  for (const rows of inputs) assert.equal(rows.length, base.length);
  for (const [i, row] of base.entries()) {
    assert.equal(model[i].image, row.image);
    assert.equal(witness[i].image, row.image);
    console.log(JSON.stringify({image:row.image, runs:pairedCartons(row.runs, model[i].runs, witness[i].runs)}));
  }
}
module.exports = {pairedCartons};
