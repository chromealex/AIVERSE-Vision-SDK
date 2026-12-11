// Fixed ten-second event audit of the original SLAM conveyor recording.
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const detectorPath = process.argv[3] && require('node:path').resolve(process.argv[3]);
const {beltRaster, beltParcels} = require(detectorPath || '../../warehouse/parcels.js');
const {parcelNumbers} = require('../../warehouse/parcel-numbers.js');

const clip = process.argv[2];
const digest = createHash('sha256').update(fs.readFileSync(clip)).digest('hex');
assert.equal(digest, '994fa9464a9269aa1180f4cb03d37ad91784c239a2238a6388fc1b763bf39725');
const [width, height] = beltRaster(1920, 1080);
const stride = width * height * 3;
const fps = 25;
const raw = execFileSync('ffmpeg', ['-v', 'error', '-i', clip, '-t', '10', '-map', '0:v:0',
  '-vf', 'fps=25,scale='+width+':'+height, '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'],
  {maxBuffer: stride * 251});
assert.equal(raw.length, stride * 250);

// Visible carton centres moving right to left through the vertical image midpoint.
// Windows recorded from source frames before inspecting detector output.
const references = [[.35, 1.10], [1.65, 2.25], [2.85, 3.55], [4.65, 5.45],
  [5.95, 6.60], [7.20, 7.90], [8.50, 9.20]];
// Approximate visible carton bounds on the 360 x 202 detector input, traced
// from source pixels. Evaluate fixed frames even if event timestamps change.
const cartonBounds = new Map([[18, [144, 158, 54, 24]], [86, [145, 156, 54, 26]]]);
const localization = [];
function boxIoU([x, y, w, h], box) {
  const overlapWidth = Math.max(0, Math.min(x+w, box.x+box.w) - Math.max(x, box.x));
  const overlapHeight = Math.max(0, Math.min(y+h, box.y+box.h) - Math.max(y, box.y));
  const intersection = overlapWidth * overlapHeight;
  return intersection / (w*h + box.w*box.h - intersection);
}
const tracker = parcelNumbers(), events = [];
const counted = new Set(), eventBoxes = [];
for (let frame = 0; frame < 250; frame++) {
  const pixels = raw.subarray(frame * stride, (frame + 1) * stride);
  const boxes = beltParcels(pixels, width, height, 3);
  if (cartonBounds.has(frame)) {
    const reference = cartonBounds.get(frame);
    localization.push({frame, reference, bestIoU: Math.max(0, ...boxes.map(box => boxIoU(reference, box)))});
  }
  const visible = tracker.frame(boxes, frame * 1000 / fps, true, width / 2);
  for (const {id, done, x, y, w, h} of visible) {
    if (!done || counted.has(id)) continue;
    counted.add(id);
    events.push(frame / fps);
    eventBoxes.push({frame, id, x, y, w, h});
  }
  assert.equal(events.length, tracker.total);
}
const used = new Set();
const matches = references.map(([start, end]) => {
  const index = events.findIndex((time, i) => !used.has(i) && time >= start && time <= end);
  if (index < 0) return null;
  used.add(index);
  return events[index];
});
console.log(JSON.stringify({references, events, raster: [width, height], eventBoxes, localization, matches, missed: references.length - used.size,
  unmatched: events.filter((_, i) => !used.has(i))}, null, 2));
