// Replay the 20 fps one.mp4 fixture from README through the Studio box detector.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {beltParcels} = require('../../warehouse/parcels.js');
const {parcelNumbers} = require('../../warehouse/parcel-numbers.js');

const width = 360, height = 202, stride = width * height * 3;
const clip = process.argv[2];
const rgb = execFileSync('ffmpeg', ['-v', 'error', '-i', clip, '-map', '0:v:0',
  '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
  {maxBuffer: 100 * stride + 1024});
assert.equal(rgb.length, 100 * stride);
const boxes = [];
for (let frame = 0; frame < 100; frame++) {
  const pixels = rgb.subarray(frame * stride, (frame + 1) * stride);
  boxes.push(beltParcels(pixels, width, height, 3));
}
const emptyBelt = beltParcels(Buffer.alloc(stride, 90), width, height, 3);
assert.deepEqual(emptyBelt, []);

function replay(missing) {
  const tracker = parcelNumbers(), ids = new Set(), events = [];
  // The documented fixture crosses at 2.5 seconds. Centre each interruption there.
  const start = 50 - Math.floor(missing / 2);
  for (const [frame, detections] of boxes.entries()) {
    const hidden = frame >= start && frame < start + missing;
    const before = tracker.total;
    const visible = tracker.frame(hidden ? emptyBelt : detections, frame * 50, true, width / 2);
    for (const parcel of visible) ids.add(parcel.id);
    if (before !== tracker.total) events.push(frame);
    if (hidden) assert.equal(tracker.total, before);
  }
  return {missing, ids: [...ids], events};
}

for (const missing of [0, 1, 4, 8, 9]) {
  const result = replay(missing);
  console.log(result);
  assert.deepEqual(result.ids, missing === 9 ? [1, 2] : [1]);
  assert.equal(result.events.length, missing === 9 ? 0 : 1);
}
