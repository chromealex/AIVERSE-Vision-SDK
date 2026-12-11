// Replay the same offline reader, midpoint line and counter used by the Studio panel.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {parcelAnalysis} = require('../../warehouse/parcel-analysis.js');
const {parcelNumbers} = require('../../warehouse/parcel-numbers.js');
const windows = require('../belts/slam-crossing-reference.json');

function replay(data, stride) {
  const read = parcelAnalysis(data, '994fa9464a9269aa1180f4cb03d37ad91784c239a2238a6388fc1b763bf39725');
  const times = data.us.filter(t => t < 10000000);
  assert.ok(data.us.at(-1) >= 10000000);
  const coverage = windows.map(() => ({frames:0, withBoxes:0, atLine:0}));
  const tracker = parcelNumbers(), counted = new Set(), events = [];
  let visited = 0;
  function observe(boxes, ms) {
    visited++;
    const index = windows.findIndex(([start,end]) => ms >= start*1000 && ms <= end*1000);
    if (index >= 0) {
      const row = coverage[index];
      row.frames++;
      if (boxes.length) row.withBoxes++;
      if (boxes.some(box => box.x <= 152 && box.x+box.w >= 152)) row.atLine++;
    }
    for (const {id, done} of tracker.frame(boxes, ms, true, 152)) {
      if (done && !counted.has(id)) {
        events.push(ms/1000);
        counted.add(id);
      }
    }
  }
  for (let i=0; i<times.length; i++) {
    if (i % stride === 0 || i === times.length-1) read(times[i]/1e6, observe);
  }
  assert.equal(visited, times.length);
  assert.equal(events.length, tracker.total);
  const covered = new Set(), extra = [];
  for (const time of events) {
    const index = windows.findIndex(([start,end]) => time >= start && time <= end);
    if (index >= 0 && !covered.has(index)) covered.add(index);
    else extra.push(time);
  }
  return {frames:visited, events, matched:covered.size, missed:windows.length-covered.size, extra, coverage};
}

const report = JSON.parse(fs.readFileSync(process.argv[2]));
const full = replay(report, 1);
assert.deepEqual(replay(report, 5), full);
console.log(JSON.stringify(full));
