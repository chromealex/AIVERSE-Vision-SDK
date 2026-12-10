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
// Score only two-minute forecasts whose outcomes are known at the slider time.
// The baseline carries forward the count available at the same issue minute.
function backtest(aisles, minute) {
  if (!Number.isInteger(minute) || minute < 5 || !aisles.length ||
      aisles.some(series => series.length <= minute))
    throw new RangeError('Expected counts from minute zero through at least minute five');
  const perAisle = aisles.map(series => {
    let trend = 0, unchanged = 0;
    for (let target = 5; target <= minute; target++) {
      const observed = series[target];
      if (!Number.isInteger(observed) || observed < 0 || observed > 10)
        throw new RangeError('Expected integer occupancy from 0 to 10');
      const issue = target - 2;
      const prediction = forecast(series.slice(issue - 3, issue + 1));
      trend += Math.abs(prediction - observed);
      unchanged += Math.abs(series[issue] - observed);
    }
    return {trend, unchanged};
  });
  const samples = minute - 4;
  const n = samples * aisles.length;
  return {
    n,
    trend: perAisle.reduce((sum, a) => sum + a.trend, 0) / n,
    unchanged: perAisle.reduce((sum, a) => sum + a.unchanged, 0) / n,
    perAisle: perAisle.map(a => ({trend: a.trend / samples, unchanged: a.unchanged / samples}))
  };
}
if (typeof module !== 'undefined') module.exports = {forecast,counts,snapshot,backtest};
