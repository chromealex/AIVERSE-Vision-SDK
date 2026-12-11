const test = require('node:test');
const assert = require('node:assert/strict');
const {detectFrame, objectFrame} = require('../vision/object-frame');
const {importFrames} = require('../scripts/import-object-frames.cjs');

test('switching a detector requires no category declaration or lookup', () => {
  const box = {x: 2, y: 4, w: 12, h: 8};
  const pixels = new Uint8Array(32 * 24 * 4);
  const detectors = [() => [box], () => [{...box, label: 'oak', mask: [1, 2]}]];
  for (const detector of detectors) {
    assert.deepEqual(detectFrame(detector, pixels, 32, 24).objects, detector());
  }
  assert.throws(() => objectFrame(32, 24, [{...box, w: 0}]));
});

test('recorded detections retain scores and do not acquire a category', () => {
  const frames = importFrames([[], [[3, 5, 23, 15, .81]]], 1280, 720);
  assert.deepEqual(frames[0].objects, []);
  assert.deepEqual(frames[1].objects, [{x: 3, y: 5, w: 20, h: 10, score: .81}]);
});

test('native model exports preserve arbitrary attributes and allow unlabelled objects', () => {
  const box = {x: 2, y: 4, w: 12, h: 8};
  const frames = [{width: 32, height: 24, objects: [
    {...box, label: 'oak', score: .9, mask: [1, 2]}, box
  ]}];
  assert.deepEqual(importFrames(frames), frames);
});
