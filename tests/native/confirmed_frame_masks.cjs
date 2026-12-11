// Evaluate independent parcel masks on frames where the native plugin has parcel evidence.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {decode} = require('../belts/mask-coverage.cjs');
const {createInterface} = require('node:readline');

function combine(native, candidates) {
  const size = 304;
  const runs = native.objects.map(() => []);
  const occupied = new Uint8Array(size * size);
  for (const [offset, length, owner] of native.maskRuns) {
    occupied.fill(1, offset, offset + length);
    for (let s = offset; s < offset + length;) {
      const n = Math.min(size - s % size, offset + length - s);
      runs[owner - 1].push(s, n);
      s += n;
    }
  }
  if (!runs.length) return runs;
  for (const [index, pixels] of decode(candidates).masks.entries()) {
    if (!pixels.size) continue;
    // Keep distinct supplementary instances and preserve the original masks pixel-for-pixel.
    let overlap = false;
    for (const p of pixels) if (occupied[p]) { overlap = true; break; }
    if (overlap) continue;
    runs.push(candidates[index]);
  }
  return runs;
}
async function replay(nativeFile, maskFile) {
  const lines = file => createInterface({input:fs.createReadStream(file), crlfDelay:Infinity});
  const native = lines(nativeFile)[Symbol.asyncIterator]();
  for await (const row of lines(maskFile)) {
    const next = await native.next();
    assert.ok(!next.done, 'Missing native frame');
    const {image, runs} = JSON.parse(row);
    console.log(JSON.stringify({image, runs:combine(JSON.parse(next.value), runs)}));
  }
  assert.ok((await native.next()).done, 'Unexpected native frame');
}
if (require.main === module) replay(...process.argv.slice(2)).catch(err => {console.error(err); process.exitCode = 1;});
module.exports = {combine};
