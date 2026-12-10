const test = require('node:test');
const assert = require('node:assert/strict');
const {parseAisleCounts} = require('../warehouse/import');

function csv(n = 8) {
  return ['minute,A,B,C,D', ...Array.from({length: n}, (_, i) =>
    [i, i % 11, 0, 7, 10].join(','))].join('\n');
}

test('reads spreadsheet BOM and CRLF, output ordered by aisle then minute', () => {
  const values = parseAisleCounts('\uFEFF' + csv().replaceAll('\n', '\r\n') + '\r\n');
  assert.deepEqual(values, [[0,1,2,3,4,5,6,7], Array(8).fill(0), Array(8).fill(7), Array(8).fill(10)]);
  assert.equal(parseAisleCounts(csv(60))[0].length, 60);
});

test('rejects invalid header, row count, missing or extra columns and gaps', () => {
  assert.throws(() => parseAisleCounts(null), TypeError);
  for (const n of [0, 7, 61]) assert.throws(() => parseAisleCounts(csv(n)), /8 to 60/);
  assert.throws(() => parseAisleCounts(csv().replace('A,B', 'B,A')), /header/);
  for (const row of ['', '3,3,0,7', '3,3,0,7,10,5'])
    assert.throws(() => parseAisleCounts(csv().replace('3,3,0,7,10', row)), /five fields/);
  for (const minute of ['', '2', '4', '3.0', '3e0'])
    assert.throws(() => parseAisleCounts(csv().replace('\n3,', '\n' + minute + ',')), /Expected minute 3/);
  assert.throws(() => parseAisleCounts(csv().replace('\n0,', '\n1,')), /Expected minute 0/);
});

test('checks decimal integers and bounds in every aisle', () => {
  for (let i = 1; i <= 4; i++) {
    for (const value of ['-1', '11', '3.5', '0x1', '1e0', '', ' ', 'NaN']) {
      const row = ['3','3','0','7','10'];
      row[i] = value;
      assert.throws(() => parseAisleCounts(csv().replace('3,3,0,7,10', row.join(','))), /integer from 0 to 10/);
    }
  }
});
