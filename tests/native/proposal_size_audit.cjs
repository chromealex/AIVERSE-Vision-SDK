// Break down raw proposal coverage by target size before mask scoring.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {raster} = require('../belts/mask-metrics.cjs');
const [dataset, trace] = process.argv.slice(2);
const polygons = JSON.parse(fs.readFileSync(path.join(dataset, 'polygons.json')));
const frames = fs.readFileSync(trace, 'utf8').trimEnd().split('\n').map(s => JSON.parse(s));
assert.equal(frames.length, polygons.length);
const counts = new Map();
for (const [i, frame] of frames.entries()) {
  for (const polygon of polygons[i]) {
    const pixels = raster(polygon);
    if (!pixels.length) continue;
    let left = 304, top = 304, right = 0, bottom = 0;
    for (const p of pixels) {
      const x = p % 304, y = Math.floor(p / 304);
      left = Math.min(left, x); top = Math.min(top, y);
      right = Math.max(right, x + 1); bottom = Math.max(bottom, y + 1);
    }
    const width = right - left, height = bottom - top;
    const short = Math.min(width, height);
    const bucket = short < 16 ? '<16' : short < 32 ? '16-31' : short < 64 ? '32-63' : '64+';
    const stats = counts.get(bucket) || {references: 0, aligned: 0};
    stats.references++;
    if (frame.beforeSuppression.some(([x, y, w, h]) => {
      const intersection = Math.max(0, Math.min(right, x + w) - Math.max(left, x)) *
        Math.max(0, Math.min(bottom, y + h) - Math.max(top, y));
      return intersection >= .5 * (width * height + w * h - intersection);
    })) stats.aligned++;
    counts.set(bucket, stats);
  }
}
console.log(JSON.stringify(Object.fromEntries(counts)));
