// Reference windows are chronological and disjoint. Credit each at most once.
function matchCrossings(events, windows) {
  const matches = windows.map(() => null), unmatched = [];
  for (const time of events) {
    const index = windows.findIndex(([a,b]) => a <= time && time <= b);
    if (index >= 0 && matches[index] === null) matches[index] = time;
    else unmatched.push(time);
  }
  const missed = matches.filter(time => time === null).length;
  return {matches, missed, unmatched};
}
module.exports = {matchCrossings};
