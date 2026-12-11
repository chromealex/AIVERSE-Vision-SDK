// Score visible instance masks on the three fixed review frames of sorting-3s.mp4.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const reference = require('./sorting-demo-reference.json');
const {parcelAnalysis} = require('../../warehouse/parcel-analysis.js');
const {decode} = require('./mask-coverage.cjs');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {assess} = require('./parcel-release.cjs');

const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const read = parcelAnalysis(report, reference.sha256);
assert.equal(read.method, 'instance-masks');
assert.equal(report.frames.length, 90);
const frames = reference.frames.map(({index, polygons}) => {
  const objects = read(report.us[index] / 1e6);
  const {masks} = decode(objects.map(box => box.runs));
  const mask = evaluate(polygons.map(raster), masks);
  return {image: String(index), expected: polygons.length, mask};
});
console.log(JSON.stringify({metrics: assess(frames), frames}, null, 2));
