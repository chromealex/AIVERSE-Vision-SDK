// Run the Studio detector on a fixed parcel-negative clip, sampled once per second.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const {spawnSync} = require('node:child_process');
const {multiSizeParcelBoxes} = require('./dense-model.cjs');

const [source] = process.argv.slice(2);
const digest = createHash('sha1').update(fs.readFileSync(source)).digest('hex');
assert.equal(digest, '8befee57ea47f8a455be2fdb1d9e4e61ff7f284e', 'Unexpected video');
const result = spawnSync('ffmpeg', ['-v', 'error', '-i', source, '-vf', 'fps=1,scale=304:304',
  '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1'], {maxBuffer: 8 * 1024 * 1024});
if (result.error) throw result.error;
assert.equal(result.status, 0, result.stderr.toString());
const stride = 304 * 304 * 3;
assert.equal(result.stdout.length, 22 * stride);
const frames = [];
for (let frame = 0; frame < 22; frame++) {
  const rgb = result.stdout.subarray(frame * stride, (frame + 1) * stride);
  const boxes = multiSizeParcelBoxes(rgb, 304, 304, 3).map(({x,y,w,h}) => [x,y,w,h]);
  frames.push({sample: frame, boxes});
}
console.log(JSON.stringify({falseBoxes: frames.reduce((sum, f) => sum + f.boxes.length, 0), frames}));
