// Test whether two masks from a second model can separate one native instance.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {decode} = require('../belts/mask-coverage.cjs');

function splitMasks(original, candidates) {
  const {owner, masks} = decode(original);
  const pieces = original.map(() => []);
  for (const [index, mask] of decode(candidates).masks.entries()) {
    const owners = new Set();
    let inside = 0;
    for (const pixel of mask) {
      if (!owner[pixel]) continue;
      owners.add(owner[pixel]);
      inside++;
    }
    if (owners.size !== 1 || inside < .5 * mask.size) continue;
    const [parent] = owners;
    pieces[parent - 1].push({runs: candidates[index], inside});
  }
  return original.flatMap((runs, i) => {
    const parts = pieces[i];
    if (parts.length !== 2 || parts[0].inside + parts[1].inside < .6 * masks[i].size) return [runs];
    return parts.map(part => part.runs);
  });
}

if (require.main === module) {
  const read = path => fs.readFileSync(path, 'utf8').trimEnd().split('\n').map(line => JSON.parse(line));
  const baseline = read(process.argv[2]), candidates = read(process.argv[3]);
  assert.equal(baseline.length, candidates.length);
  for (const [index, {image, runs}] of baseline.entries()) {
    assert.equal(image, candidates[index].image);
    console.log(JSON.stringify({image, runs: splitMasks(runs, candidates[index].runs)}));
  }
}
module.exports = {splitMasks};
