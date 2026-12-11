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

test('merge evidence needs exclusive pixels on each side and a localized prediction', () => {
  const {coversBoth} = require('./touching_pairs.cjs');
  const a = new Set([0,1,2]), b = new Set([2,3,4]);
  assert.ok(coversBoth(new Set([0,2,4]), a, b));
  assert.equal(coversBoth(new Set([2]), a, b), false);
  assert.equal(coversBoth(a, a, a), false);
  assert.equal(coversBoth(new Set([0,1,2,3,4,5,6,7,8,9,10]), a, b), false);
});

test('pairs with two distinct matches are excluded from merge evidence', () => {
  const {countMergeEvidence} = require('./touching_pairs.cjs');
  const counts = {oneMatched: {pairs: 0, sharedMask: 0}, neitherMatched: {pairs: 0, sharedMask: 0}};
  const refs = [[10,11], [12,13]], masks = [new Set([10,11,12,13])];
  for (const detected of [[true,true], [true,false], [false,false]]) {
    countMergeEvidence(refs, masks, detected, counts);
  }
  assert.deepEqual(counts, {oneMatched: {pairs: 1, sharedMask: 1}, neitherMatched: {pairs: 1, sharedMask: 1}});
});
