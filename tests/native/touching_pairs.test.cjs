const assert = require('node:assert/strict');
const {test} = require('node:test');
const {touchingPairs} = require('./touching_pairs.cjs');

test('empty masks, separated masks and consecutive pixels across a row boundary', () => {
  assert.deepEqual(touchingPairs([[303], [304], [], [306]]), []);
});

test('overlap, edge and corner contact each count once per reference pair', () => {
  const references = [[10, 11], [11], [316], [317]];
  assert.deepEqual(touchingPairs(references), [[0, 1], [0, 2], [1, 2], [2, 3]]);
});
