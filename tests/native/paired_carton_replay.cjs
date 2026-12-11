// Admit adjacent new instances when each agrees across two model replays.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {decode} = require('../belts/mask-coverage.cjs');
const {touchingPairs} = require('./touching_pairs.cjs');

function pairedCartons(original, proposals, otherView, scoredWitnesses = false) {
  const {owner} = decode(original);
  // Scored detections may overlap; keep each witness intact.
  const witnesses = scoredWitnesses
    ? otherView.filter(item => item.score >= .75).map(item => decode([item.runs]).masks[0])
    : decode(otherView).masks;
  const candidates = [];
  for (const [index, mask] of decode(proposals).masks.entries()) {
    if (!mask.size || Array.from(mask).some(pixel => owner[pixel])) continue;
    for (const witness of witnesses) {
      if (Math.min(mask.size, witness.size) < .65 * Math.max(mask.size, witness.size)) continue;
      let overlap = 0;
      for (const pixel of mask) if (witness.has(pixel)) overlap++;
      if (overlap >= .65 * (mask.size + witness.size - overlap)) {
        candidates.push({mask, index});
        break;
      }
    }
  }
  const adjacent = new Set(touchingPairs(candidates.map(c => c.mask)).flat());
  return original.concat(candidates.filter((_, i) => adjacent.has(i)).map(c => proposals[c.index]));
}

if (require.main === module) {
  const args = process.argv.slice(2);
  const scored = args[0] === '--scored-witness';
  if (scored) args.shift();
  const inputs = args.map(p => fs.readFileSync(p, 'utf8').trimEnd().split('\n').map(l => JSON.parse(l)));
  assert.equal(inputs.length, 3);
  const [base, model, witness] = inputs;
  for (const rows of inputs) assert.equal(rows.length, base.length);
  for (const [i, row] of base.entries()) {
    assert.equal(model[i].image, row.image);
    assert.equal(witness[i].image, row.image);
    console.log(JSON.stringify({image:row.image, runs:pairedCartons(row.runs, model[i].runs, scored ? witness[i].extra : witness[i].runs, scored)}));
  }
}
module.exports = {pairedCartons};
