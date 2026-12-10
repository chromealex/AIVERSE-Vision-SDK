const test = require('node:test');
const assert = require('node:assert/strict');
const {backtest, counts} = require('../warehouse/forecast');

test('uses the same issue minute for the trend and last-count baseline', () => {
  const up = [0,1,2,3,4,5,6,7];
  const flat = Array(8).fill(7);
  assert.deepEqual(backtest([up, flat], 7), {
    n: 6, trend: 0, unchanged: 1,
    perAisle: [{trend: 0, unchanged: 2}, {trend: 0, unchanged: 0}]
  });
});

test('the first score uses only minutes 0–3 to predict minute 5, even after a reversal', () => {
  const r = backtest([[0,1,2,3,9,3]], 5);
  assert.equal(r.n, 1);
  assert.equal(r.trend, 2);
  assert.equal(r.unchanged, 0);
});

test('a later observation never changes the history shown at an earlier minute', () => {
  for (let m = 5; m < counts[0].length; m++) {
    const r = backtest(counts, m);
    assert.equal(r.n, 4 * (m - 4));
    assert.deepEqual(r, backtest(counts.map(a => a.slice(0, m + 1)), m));
  }
});

test('rejects incomplete or invalid observations', () => {
  assert.throws(() => backtest(counts, 4), RangeError);
  assert.throws(() => backtest([], 5), RangeError);
  assert.throws(() => backtest([[1,2,3,4,5]], 5), RangeError);
  assert.throws(() => backtest([[1,2,3,4,5,11]], 5), RangeError);
});
