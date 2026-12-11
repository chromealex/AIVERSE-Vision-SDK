const test = require('node:test');
const assert = require('node:assert/strict');
const {adjacentCartons} = require('./adjacent_carton_replay.cjs');

test('only disjoint neighbors of corroborated native instances are added', () => {
  const base = [[20, 10], [50, 20]];
  assert.deepEqual(adjacentCartons(base, [[20, 8], [31, 3], [36, 3], [48, 3], [70, 2]]),
    [...base, [31, 3]]);
});

test('proximity does not wrap at a raster edge', () => {
  assert.deepEqual(adjacentCartons([[300, 4]], [[300, 4], [304, 3]]), [[300, 4]]);
});

test('optional second view must agree on the added instance', () => {
  const base = [[20, 10]], proposals = [[20, 10], [31, 5]];
  assert.deepEqual(adjacentCartons(base, proposals, [[20, 10]]), base);
  assert.deepEqual(adjacentCartons(base, proposals, [[32, 4]]), proposals);
});
