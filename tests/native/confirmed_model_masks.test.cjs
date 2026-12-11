const test = require('node:test');
const assert = require('node:assert/strict');
const {confirm} = require('./confirmed_model_masks.cjs');

test('additional model must confirm the same parcel, even when witnesses overlap', () => {
  const original = [[20, 3]], proposals = [[0, 10], [20, 3]];
  const native = {objects: [[0, 0, 10, 1]], maskRuns: [[0, 10, 1]]};
  assert.deepEqual(confirm(original, proposals, native), [[20, 3], [0, 10]]);
  for (const extra of [[], [{score: .74, runs: [0, 10]}], [{score: 1, runs: [20, 3]}]]) {
    assert.deepEqual(confirm(original, proposals, native, extra), original);
  }
  const overlapping = [{score: 1, runs: [7, 5]}, {score: .75, runs: [0, 10]}];
  assert.deepEqual(confirm(original, proposals, native, overlapping), [[20, 3], [0, 10]]);
});
