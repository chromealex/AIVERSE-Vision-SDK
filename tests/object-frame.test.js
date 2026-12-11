const test = require('node:test');
const assert = require('node:assert/strict');
const {objectFrame, labeledBoxes, cornerDetections} = require('../vision/object-frame');

test('conveyor and road inputs share frame geometry and preserve detector metadata', () => {
  const box = {x: 2, y: 4, w: 12, h: 8};
  const detections = [...labeledBoxes('parcel', [{...box, mask: [1, 2]}]),
    ...cornerDetections('car', [[2, 4, 14, 12, .9]])];
  const frame = objectFrame(32, 24, detections);
  assert.deepEqual(frame.counts, {parcel: 1, car: 1});
  assert.deepEqual(frame.objects, [{...box, mask: [1, 2], label: 'parcel'},
    {...box, label: 'car', score: .9}]);
  assert.deepEqual(objectFrame(32, 24, []).counts, {});
  assert.throws(() => objectFrame(32, 24, [{...box, label: 'car', w: 0}]));
});

test('road export preserves empty frames and avoids guessing vehicle subtypes', () => {
  const {roadFrames} = require('../scripts/import-road-frames.cjs');
  const frames = roadFrames([[], [[3, 5, 23, 15, .81]]], 1280, 720);
  assert.deepEqual(frames[0].objects, []);
  assert.deepEqual(frames[1].counts, {vehicle: 1});
  assert.equal(frames[1].objects[0].w, 20);
});
