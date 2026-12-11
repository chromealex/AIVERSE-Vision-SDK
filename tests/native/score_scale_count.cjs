const fs = require('node:fs');
const {matchCrossings} = require('../belts/match-crossings.cjs');
const assert = require('node:assert/strict');
const {parcelNumbers} = require('../../warehouse/parcel-numbers.js');
const {positive, series} = JSON.parse(fs.readFileSync(0,'utf8'));
// Visible boxes for the crossing carton, traced on the original 360x202 frames.
// These post-run annotations diagnose reported events; time-window scoring stays fixed.
const eventTargets = new Map([
  [57, [143,162,40,17]], [201, [155,155,42,29]],
  [227,[158,159,33,26]], [229,[153,159,34,26]]
]);
function eventIoU(box, [a,b,c,d]) {
  const x = box.x*360/304, y = box.y*202/304;
  const w = box.w*360/304, h = box.h*202/304;
  const intersection = Math.max(0, Math.min(x+w,a+c)-Math.max(x,a)) *
    Math.max(0, Math.min(y+h,b+d)-Math.max(y,b));
  return intersection/(w*h+c*d-intersection);
}
const windows = positive ? require('../belts/slam-crossing-reference.json') : [];
for (const [mode, frames] of Object.entries(series)) {
  const tracker = parcelNumbers({crossingTimes:true}), counted = new Set(), events = [];
  let boxes = 0, nonempty = 0;
  const localized = [];
  for (const [i, row] of frames.entries()) {
    const detections = row.map(([x,y,w,h]) => ({x,y,w,h}));
    boxes += row.length;
    if (row.length) nonempty++;
    for (const box of tracker.frame(detections,i*40,true,152)) {
      const {id,done} = box;
      if (done && !counted.has(id)) {
        events.push(i/25);
        if (positive && eventTargets.has(i)) {
          localized.push({frame:i, id, crossedBetweenMs:box.crossedBetweenMs, confirmedAtMs:box.confirmedAtMs, boxIoU:eventIoU(box, eventTargets.get(i))});
        }
        counted.add(id);
      }
    }
  }
  assert.equal(events.length, tracker.total);
  const {missed, unmatched:extra} = matchCrossings(events, windows);
  console.log(JSON.stringify({mode, frames:frames.length, boxes, nonempty, events,
    matched:windows.length-missed, missed, extra, localized}));
}
