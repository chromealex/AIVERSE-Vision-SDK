const assert = require('node:assert/strict');

function nativeMaskSets(frame) {
  const items = frame.objects.map(() => new Set());
  let end = 0;
  for (const [offset, length, owner] of frame.maskRuns) {
    assert.ok(Number.isInteger(offset) && Number.isInteger(length) && offset >= end && length > 0 && offset + length <= 304 * 304);
    assert.ok(Number.isInteger(owner) && owner >= 1 && owner <= items.length);
    end = offset + length;
    for (let p = offset; p < end; p++) items[owner - 1].add(p);
  }
  return items;
}

module.exports = {nativeMaskSets};
