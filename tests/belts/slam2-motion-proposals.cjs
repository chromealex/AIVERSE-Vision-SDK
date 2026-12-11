// Whole-frame fixed-camera experiment. Past frames only. Regions are proposals.
const {execFileSync} = require('node:child_process');
const {readFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const {parcelMasks} = require('./dense-model.cjs');
const {evaluate, raster} = require('./mask-metrics.cjs');
const {frames} = require('./slam2-visible-reference.json');
const file = process.argv[2];
if (createHash('sha256').update(readFileSync(file)).digest('hex') !==
    '688d4ad4f24240153d1b75089f1fbf5480135347472e827ff40b0289e25bf948')
  throw Error('Expected the pinned SLAM-2 video');
const size = 304, grid = size / 2, stride = size * size * 3;
const rgb = execFileSync('ffmpeg', ['-v','error','-i',file,'-frames:v','96','-vf',
  'scale=304:304','-pix_fmt','rgb24','-f','rawvideo','-'], {maxBuffer: 96 * stride});
if (rgb.length !== 96 * stride) throw Error('Incomplete clip');

function proposals(index) {
  const lag = Math.min(10, Math.floor(index / 3));
  const active = new Uint8Array(grid * grid);
  for (let i = 0; i < active.length; i++) {
    const pos = index * stride + 3 * (2 * Math.floor(i / grid) * size + 2 * (i % grid));
    let votes = 0;
    for (let k = 1; k <= 3; k++) {
      const prev = pos - k * lag * stride;
      let delta = 0;
      for (let c = 0; c < 3; c++) delta += Math.abs(rgb[pos + c] - rgb[prev + c]);
      if (delta > 75) votes++;
    }
    active[i] = Number(votes >= 2);
  }
  const boxes = [];
  for (let i = 0; i < active.length; i++) {
    if (!active[i]) continue;
    const queue = [i];
    let left = grid, top = grid, right = 0, bottom = 0;
    active[i] = 0;
    for (let head = 0; head < queue.length; head++) {
      const x = queue[head] % grid, y = Math.floor(queue[head] / grid);
      left = Math.min(left,x); right = Math.max(right,x);
      top = Math.min(top,y); bottom = Math.max(bottom,y);
      for (let ny = Math.max(0,y-1); ny <= Math.min(grid-1,y+1); ny++) {
        for (let nx = Math.max(0,x-1); nx <= Math.min(grid-1,x+1); nx++) {
          const n = ny * grid + nx;
          if (active[n]) { active[n] = 0; queue.push(n); }
        }
      }
    }
    if (queue.length >= 16) boxes.push({x:2*left,y:2*top,w:2*(right-left+1),h:2*(bottom-top+1)});
  }
  return boxes;
}

for (const {index, polygons} of frames) {
  const boxes = proposals(index);
  const owners = parcelMasks(rgb.subarray(index*stride,(index+1)*stride),size,size,boxes,3);
  const masks = boxes.map(() => new Set());
  owners.forEach((id, pixel) => { if (id) masks[id-1].add(pixel); });
  const matches = evaluate(polygons.map(raster),masks).filter(iou => iou >= .5);
  console.log({index, proposals: boxes.length, labelled: polygons.length, matches});
}
