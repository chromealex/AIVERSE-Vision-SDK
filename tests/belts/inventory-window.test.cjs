const test = require('node:test');
const assert = require('node:assert/strict');
const {medianCounts} = require('./inventory-window.cjs');

test('step changes at 50 Hz take 100 ms upward and 80 ms downward', () => {
  const values = [...Array(12).fill(1), ...Array(12).fill(2), ...Array(12).fill(1)];
  const output = medianCounts(values.map((_,i) => i*20000), values);
  assert.equal(output.indexOf(2), 17);
  assert.equal(output.indexOf(1,24), 28);
});

test('a gap of exactly one window discards old observations', () => {
  assert.deepEqual(medianCounts([0,20000,220000],[4,4,0]),[4,4,0]);
});
