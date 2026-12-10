'use strict';

// Return one series per aisle, in A–D order, indexed by minute.
function parseAisleCounts(csv) {
  if (typeof csv !== 'string') throw new TypeError('Expected CSV text.');
  const lines = csv.trimEnd().split(/\r\n?|\n/);
  const fields = line => line.split(',').map(value => value.trim());
  if (fields(lines.shift()).join(',') !== 'minute,A,B,C,D')
    throw new Error('Expected the header minute,A,B,C,D.');
  if (lines.length < 8 || lines.length > 60)
    throw new RangeError('Expected 8 to 60 data rows.');
  const series = [[], [], [], []];
  lines.forEach((line, minute) => {
    const row = fields(line);
    if (row.length !== 5) throw new Error('Row ' + (minute + 2) + ' must have five fields.');
    if (!/^\d+$/.test(row[0]) || Number(row[0]) !== minute)
      throw new RangeError('Expected minute ' + minute + ' on row ' + (minute + 2) + '.');
    series.forEach((values, i) => {
      const field = row[i + 1];
      if (!/^\d+$/.test(field) || Number(field) > 10)
        throw new RangeError('Minute ' + minute + ', aisle ' + 'ABCD'[i] + ' requires an integer from 0 to 10.');
      values.push(Number(field));
    });
  });
  return series;
}

if (typeof module !== 'undefined') module.exports = {parseAisleCounts};
