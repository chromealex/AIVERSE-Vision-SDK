// Compare the Studio reader's pixel owners with an ordered native video replay.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {createReadStream, readFileSync} = require('node:fs');
const {createInterface} = require('node:readline');
const {parcelAnalysis, analysisMaskOwners} = require('../../warehouse/parcel-analysis.js');

async function verify(video, sidecar, replay) {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(video)) hash.update(chunk);
  const data = JSON.parse(readFileSync(sidecar, 'utf8'));
  const read = parcelAnalysis(data, hash.digest('hex'));
  const metadata = JSON.parse(execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0',
    '-show_entries', 'stream=time_base:format=format_name:frame=best_effort_timestamp',
    '-of', 'json', video], {encoding:'utf8', maxBuffer:64*1024*1024}));
  const [num, den] = metadata.streams[0].time_base.split('/').map(Number);
  const pts = metadata.frames.map(f=>Math.round(f.best_effort_timestamp*num*1e6/den));
  const origin = metadata.format.format_name.split(',').includes('mp4') ? Math.min(0, pts[0]) : pts[0];
  assert.deepEqual(data.us, pts.map(t=>t-origin), 'Presentation timeline differs');
  let frames = 0, instances = 0;
  for await (const line of createInterface({input:createReadStream(replay), crlfDelay:Infinity})) {
    assert.ok(frames < data.us.length, 'Extra native frame');
    const native = JSON.parse(line);
    const items = read(data.us[frames] / 1e6);
    assert.equal(items.length, native.objects.length);
    const expected = new Uint16Array(304*304);
    for (const [offset, length, owner] of native.maskRuns) expected.fill(owner, offset, offset+length);
    assert.deepEqual(analysisMaskOwners(items), expected, 'Mask mismatch on frame '+frames);
    instances += items.length;
    frames++;
  }
  assert.equal(frames, data.us.length, 'Missing native frames');
  console.log(`${frames} Studio frames, ${instances} instance masks verified`);
}

verify(...process.argv.slice(2)).catch(error=>{console.error(error);process.exitCode=1});
