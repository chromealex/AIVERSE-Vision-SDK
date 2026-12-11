const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync} = require('node:child_process');

test('distinguish a shared proposal, a suppressed neighbour and two matched masks', t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'parcel-losses-'));
  t.after(() => fs.rmSync(dir, {recursive:true, force:true}));
  // One joined box has exactly 0.50 IoU with either equal-sized parcel.
  const polygons = [[0,0,2,0,2,1,0,1], [2,0,4,0,4,1,2,1]];
  const joined = [0,0,4,1], left = [0,0,2,1];
  const traces = [
    {acceptedFrame:true, beforeSuppression:[joined], proposals:[joined]},
    {acceptedFrame:true, beforeSuppression:[joined,left], proposals:[joined]},
    {acceptedFrame:true, beforeSuppression:[joined,left], proposals:[joined,left]}
  ];
  const frames = [
    {objects:[joined], maskRuns:[[0,4,1]]},
    {objects:[joined], maskRuns:[[0,4,1]]},
    {objects:[joined,left], maskRuns:[[0,2,2],[2,2,1]]}
  ];
  fs.writeFileSync(path.join(dir,'polygons.json'),JSON.stringify(frames.map(()=>polygons)));
  const lines = (name, data) => {
    const file = path.join(dir,name);
    fs.writeFileSync(file,data.map(row=>JSON.stringify(row)).join('\n')+'\n');
    return file;
  };
  const output = execFileSync(process.execPath,[path.join(__dirname,'proposal_losses.cjs'),dir,
    lines('stages',traces),lines('predictions',frames),'--pairs']);
  const result = JSON.parse(output);
  assert.equal(result.maskMatched,4);
  assert.deepEqual(result.touchingPairs,{
    total:3, bothMaskMatched:1, neitherHasCandidate:0, onlyOneHasCandidate:0, shareOnlyCandidate:1,
    lostDuringSuppression:1, frameRejected:0, lostDuringSelection:0, retainedBoxesWithoutTwoMaskMatches:0
  });
});
