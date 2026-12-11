// Exercise the installed distribution through the consumer's Node resolution path.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createRequire} = require('node:module');
const {performance} = require('node:perf_hooks');
const studio = require('./dense-model.cjs');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {assess, checks} = require('./parcel-release.cjs');

const [consumer, dataset, output] = process.argv.slice(2);
const requirePackage = createRequire(path.resolve(consumer, 'package.json'));
const {segmentParcels} = requirePackage('@aiverse/vision-sdk');
const read = name => JSON.parse(fs.readFileSync(path.join(dataset, name), 'utf8'));
const names = read('names.json');
const polygons = read('polygons.json');
const rgb = fs.readFileSync(path.join(dataset, 'test.rgb'));
const width = 304, height = 304, stride = width * height * 3;
assert.ok(names.length > 0);
assert.equal(names.length, polygons.length);
assert.equal(rgb.length, stride * names.length);
const times = [];
const frames = names.map((image, index) => {
  const pixels = rgb.subarray(index*stride, (index+1)*stride);
  const start = performance.now();
  const result = segmentParcels(pixels, 3);
  times.push(performance.now()-start);
  const boxes = studio.multiSizeParcelBoxes(pixels, width, height, 3);
  assert.deepEqual(result.objects, boxes, image);
  const owners = studio.parcelMasks(pixels, width, height, boxes, 3);
  assert.deepEqual(result.owners, owners, image);
  const instances = boxes.map(() => new Set());
  for (let i=0; i<result.owners.length; i++) {
    const owner = result.owners[i];
    if (owner) instances[owner-1].add(i);
  }
  const refs = polygons[index].map(raster);
  return {image, expected:refs.length, mask:evaluate(refs, instances)};
});
const metrics = assess(frames);
const elapsed = times.reduce((a,b) => a+b, 0);
times.sort((a,b) => a-b);
const timing = {fps:1000*frames.length/elapsed, p95Ms:times[Math.ceil(.95*times.length)-1]};
fs.writeFileSync(output, JSON.stringify({identicalFrames:frames.length, metrics, checks:checks(metrics), timing, frames}, null, 2)+'\n');
console.log(JSON.stringify({dataset:path.basename(dataset), metrics, timing}));
