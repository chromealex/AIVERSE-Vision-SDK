const test = require('node:test');
const assert = require('node:assert/strict');
const {trimScannerRegion} = require('../warehouse/parcels');

test('Trimming distinguishes attached red panels from a separated scanner region', () => {
  const box = {x: 4, y: 3, w: 100, h: 24};
  const width = 110, height = 32;
  for (const channels of [3, 4]) {
    for (const mirror of [false, true]) {
      function refine(redAt) {
        const pixels = new Uint8Array(width * height * channels).fill(80);
        for (let y = box.y; y < box.y + box.h; y++) {
          for (let x = 0; x < box.w; x++) {
            const col = mirror ? box.w - 1 - x : x;
            const rgb = col >= 50 && col < 90 ? [187,162,136] : redAt(col) ? [230,34,27] : [80,80,80];
            pixels.set(rgb, (y*width+box.x+x)*channels);
          }
        }
        return trimScannerRegion(pixels,width,channels,box);
      }
      assert.deepEqual(refine(x => x < 50), box);
      assert.deepEqual(refine(x => x < 35 || x >= 96), box);
      const trimmed = refine(x => x < 35);
      assert.deepEqual(trimmed,{...box,x:box.x+(mirror?6:46),w:48});
    }
  }
});
