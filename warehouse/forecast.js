'use strict';
// Each sample is a minute's aggregate number of occupied robot slots.
function forecast(history, capacity = 10) {
  if (!Number.isInteger(capacity) || capacity < 1 || history.length < 4 ||
      !history.every(v => Number.isInteger(v) && v >= 0 && v <= capacity))
    throw new RangeError('Expected at least four valid minute counts');
  const current = history.at(-1);
  const trend = (current - history.at(-4)) / 3;
  return Math.min(capacity, Math.max(0, Math.round(current + 2 * trend)));
}
const counts = [
  [2,3,3,4,4,5,6,7,8,9,9,8,7,6,5,5,4,3,2,2,3,4,5,6],
  [4,4,5,5,4,5,4,4,3,3,4,4,5,6,7,8,9,9,8,8,7,6,5,5],
  [8,8,7,6,6,5,4,3,2,2,2,3,3,4,5,4,4,4,4,5,5,6,6,5],
  [2,2,2,3,3,3,3,4,5,6,7,8,8,7,6,5,4,3,3,3,2,2,2,2]
];
function snapshot(series, minute) {
  const history = series.slice(0, minute+1);
  return {current:history.at(-1), future:forecast(history),
    prior:minute >= 5 ? forecast(history.slice(0,-2)) : null};
}
if (typeof module !== 'undefined') module.exports = {forecast,counts,snapshot};
