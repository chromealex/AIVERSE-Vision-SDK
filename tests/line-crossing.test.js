const test = require('node:test');
const assert = require('node:assert/strict');
const {observeLineCrossing} = require('../vision/line-crossing');

test('line counting only needs geometry and caller-owned track state', () => {
  for (const vertical of [true, false]) {
    const track = {};
    const events = [10, 4, 9, 11, 16, 3].map(center => {
      const box = {x: 0, y: 0, w: 12, h: 12};
      box[vertical ? 'x' : 'y'] = center - 6;
      return observeLineCrossing(track, box, vertical, 10);
    });
    assert.deepEqual(events, [false, false, false, false, true, false]);
    assert.equal(track.done, true);
  }
});
