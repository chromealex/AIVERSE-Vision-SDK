const test = require('node:test');
const assert = require('node:assert/strict');
const {pairedCartons} = require('./paired_carton_replay.cjs');

test('both neighbors require separate support, singletons stay excluded', () => {
  const masks = [[0, 3], [3, 5], [12, 4]];
  assert.deepEqual(pairedCartons([], masks, masks), masks.slice(0, 2));
  assert.deepEqual(pairedCartons([], masks, [[0, 8]]), []);
  assert.deepEqual(pairedCartons([[1, 1]], masks, masks), [[1, 1]]);
});

test('accepts a touching group once per mask', () => {
  const masks = [[0, 3], [3, 5], [8, 4]];
  assert.deepEqual(pairedCartons([], masks, masks), masks);
});
