// Confirm a second model's supplementary instances against native crop masks.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {createInterface} = require('node:readline');
const {decode} = require('../belts/mask-coverage.cjs');
const {nativeRuns} = require('./confirmed_frame_masks.cjs');

function confirm(original, proposals, witness) {
  const {owner} = decode(original);
  const support = decode(nativeRuns(witness));
  const result = original.slice();
  for (const [i, mask] of decode(proposals).masks.entries()) {
    if (!mask.size) continue;
    const intersections = new Map();
    let occupied = false;
    for (const pixel of mask) {
      if (owner[pixel]) {
        occupied = true;
        break;
      }
      const id = support.owner[pixel];
      if (id) intersections.set(id, (intersections.get(id) || 0) + 1);
    }
    if (occupied) continue;
    for (const [id, overlap] of intersections) {
      const union = mask.size + support.masks[id-1].size - overlap;
      if (overlap >= .65 * union) {
        result.push(proposals[i]);
        break;
      }
    }
  }
  return result;
}

async function replay(paths) {
  assert.equal(paths.length, 3);
  const inputs = paths.map(path => createInterface({input:fs.createReadStream(path)}));
  const [base, candidate, witness] = inputs.map(input => input[Symbol.asyncIterator]());
  try {
    for await (const line of base) {
      const [next, support] = await Promise.all([candidate.next(), witness.next()]);
      assert.ok(!next.done && !support.done, 'Incomplete model replay');
      const original = JSON.parse(line), model = JSON.parse(next.value);
      assert.equal(original.image, model.image);
      const runs = confirm(original.runs, model.runs, JSON.parse(support.value));
      console.log(JSON.stringify({image:original.image, runs}));
    }
    assert.ok((await candidate.next()).done && (await witness.next()).done, 'Unexpected extra frames');
  } finally {
    inputs.forEach(input => input.close());
  }
}
if (require.main === module) replay(process.argv.slice(2)).catch(err => {console.error(err); process.exitCode = 1;});
module.exports = {confirm};
