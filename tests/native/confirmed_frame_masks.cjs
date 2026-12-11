// Compare frame-level evidence with verification of each independent parcel mask.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {decode} = require('../belts/mask-coverage.cjs');
const {createInterface} = require('node:readline');

function verifyCrop(data, runs, mode) {
  const {consistentCartonPatch, printedPatchAgreement, cartonPatchScore, stableCartonMask, parcelMasks} = require('../belts/dense-model.cjs');
  let left = 304, top = 304, right = 0, bottom = 0;
  for (let i = 0; i < runs.length; i += 2) {
    const x = runs[i] % 304, y = Math.floor(runs[i] / 304);
    left = Math.min(left, x); top = Math.min(top, y);
    right = Math.max(right, x + runs[i+1]); bottom = Math.max(bottom, y+1);
  }
  const box = {x:left, y:top, w:right-left, h:bottom-top};
  if (mode === '--printed') {
    return printedPatchAgreement((flipX, flipY) => cartonPatchScore(data, 3, box, flipX, flipY, true));
  }
  const consistent = consistentCartonPatch(box, (flipX, flipY) => cartonPatchScore(data, 3, box, flipX, flipY));
  return consistent && (mode !== '--stable' || stableCartonMask(box, b => parcelMasks(data, 304, 304, [b], 3)));
}

function nativeRuns(native) {
  const size = 304;
  const runs = native.objects.map(() => []);
  let end = 0;
  for (const [offset, length, owner] of native.maskRuns) {
    assert.ok(Number.isInteger(owner) && owner >= 1 && owner <= runs.length);
    assert.ok(Number.isInteger(offset) && offset >= end && Number.isInteger(length) && length > 0);
    end = offset + length;
    assert.ok(end <= size*size);
    for (let s = offset; s < offset + length;) {
      const n = Math.min(size - s % size, offset + length - s);
      runs[owner - 1].push(s, n);
      s += n;
    }
  }
  return runs;
}

function combine(native, candidates, verify) {
  const runs = nativeRuns(native);
  const occupied = new Uint8Array(304*304);
  for (const [offset, length] of native.maskRuns) occupied.fill(1, offset, offset+length);
  if (!verify && !runs.length) return runs;
  for (const [index, pixels] of decode(candidates).masks.entries()) {
    if (!pixels.size) continue;
    // Keep distinct supplementary instances and preserve the original masks pixel-for-pixel.
    let overlap = false;
    for (const p of pixels) if (occupied[p]) { overlap = true; break; }
    if (overlap || (verify && !verify(candidates[index]))) continue;
    runs.push(candidates[index]);
  }
  return runs;
}
async function replay(nativeFile, maskFile, dataset, ...options) {
  const nativeInput = options.includes('--native-candidates');
  const modes = options.filter(flag => flag !== '--native-candidates');
  assert.ok(modes.length <= 1 && (!nativeInput || dataset), 'Native candidate replay requires an ordered dataset');
  const [mode] = modes;
  assert.ok(mode === undefined || (dataset && ['--stable', '--printed'].includes(mode)), 'Expected dataset for crop verification');
  const lines = file => createInterface({input:fs.createReadStream(file), crlfDelay:Infinity});
  const native = lines(nativeFile)[Symbol.asyncIterator]();
  const path = require('node:path');
  const names = dataset && JSON.parse(fs.readFileSync(path.join(dataset, 'names.json')));
  const rgb = dataset && fs.openSync(path.join(dataset, 'test.rgb'), 'r');
  const data = Buffer.alloc(304 * 304 * 3);
  let frame = 0;
  try {
    if (dataset) assert.equal(fs.fstatSync(rgb).size, names.length * data.length);
    for await (const row of lines(maskFile)) {
      const next = await native.next();
      assert.ok(!next.done, 'Missing native frame');
      const candidate = JSON.parse(row);
      const image = nativeInput ? names[frame] : candidate.image;
      const runs = nativeInput ? nativeRuns(candidate) : candidate.runs;
      if (dataset) {
        assert.equal(image, names[frame]);
        assert.equal(fs.readSync(rgb, data, 0, data.length, frame * data.length), data.length);
      }
      const verify = dataset && (mask => verifyCrop(data, mask, mode));
      console.log(JSON.stringify({image, runs:combine(JSON.parse(next.value), runs, verify)}));
      frame++;
    }
    assert.ok((await native.next()).done, 'Unexpected native frame');
    if (dataset) assert.equal(frame, names.length);
  } finally {
    if (dataset) fs.closeSync(rgb);
  }
}
if (require.main === module) replay(...process.argv.slice(2)).catch(err => {console.error(err); process.exitCode = 1;});
module.exports = {combine, nativeRuns};
