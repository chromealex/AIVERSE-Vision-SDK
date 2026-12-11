const fs = require('node:fs');
const {matchCrossings} = require('../belts/match-crossings.cjs');
const assert = require('node:assert/strict');
const {parcelNumbers} = require('../../warehouse/parcel-numbers.js');
const {positive, series} = JSON.parse(fs.readFileSync(0,'utf8'));
const windows = positive ? require('../belts/slam-crossing-reference.json') : [];
for (const [mode, frames] of Object.entries(series)) {
  const tracker = parcelNumbers(), counted = new Set(), events = [];
  let boxes = 0, nonempty = 0;
  for (const [i, row] of frames.entries()) {
    const detections = row.map(([x,y,w,h]) => ({x,y,w,h}));
    boxes += row.length;
    if (row.length) nonempty++;
    for (const {id,done} of tracker.frame(detections,i*40,true,152)) {
      if (done && !counted.has(id)) {
        events.push(i/25);
        counted.add(id);
      }
    }
  }
  assert.equal(events.length, tracker.total);
  const {missed, unmatched:extra} = matchCrossings(events, windows);
  console.log(JSON.stringify({mode, frames:frames.length, boxes, nonempty, events,
    matched:windows.length-missed, missed, extra}));
}
