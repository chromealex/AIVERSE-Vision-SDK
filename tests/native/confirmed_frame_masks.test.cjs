const assert = require('node:assert/strict');
const {test} = require('node:test');
const {combine} = require('./confirmed_frame_masks.cjs');

test('crop mode can recover a verified parcel on a frame without native detections', () => {
  const native = {objects:[], maskRuns:[]};
  const candidates = [[8, 1], [20, 2]];
  assert.deepEqual(combine(native, candidates), []);
  assert.deepEqual(combine(native, candidates, mask => mask[0] === 20), [[20, 2]]);
});

test('native owners retain their pixels before supplementary crops are considered', () => {
  const native = {objects:[[3, 0, 2, 1]], maskRuns:[[3, 2, 1]]};
  const verified = [];
  const result = combine(native, [[2, 2], [12, 1]], mask => {verified.push(mask); return true;});
  assert.deepEqual(result, [[3, 2], [12, 1]]);
  assert.deepEqual(verified, [[12, 1]]);
});
