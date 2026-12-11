// Feed annotated boxes only to the diagnostic mask pass.
const fs = require('node:fs');
const {createHash} = require('node:crypto');
const {denseParcelCandidates, multiSizeParcelBoxes, parcelMasks} = require('./dense-model.cjs');
const {evaluate, raster} = require('./mask-metrics.cjs');
const reference = require('./slam2-visible-reference.json');

const rgb = fs.readFileSync(process.argv[2]);
if (createHash('sha256').update(rgb).digest('hex') !== reference.rgbSha256)
  throw Error('Expected the four pinned SLAM-2 RGB frames');
const [width, height] = reference.raster;
const stride = width * height * 3;

function bounds(polygon) {
  const xs = polygon.filter((_, i) => i % 2 === 0);
  const ys = polygon.filter((_, i) => i % 2 === 1);
  const x = Math.min(...xs), y = Math.min(...ys);
  return {x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y};
}

function overlap(a, b) {
  const w = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
  const h = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  return w * h / (a.w * a.h + b.w * b.h - w * h);
}

for (const [i, {index, polygons}] of reference.frames.entries()) {
  const frame = rgb.subarray(i * stride, (i + 1) * stride);
  const annotated = polygons.map(bounds);
  const candidates = denseParcelCandidates(frame, width, height, 3);
  const final = multiSizeParcelBoxes(frame, width, height, 3);
  const owner = parcelMasks(frame, width, height, annotated, 3);
  const masks = annotated.map(() => new Set());
  owner.forEach((id, pixel) => { if (id) masks[id - 1].add(pixel); });
  const best = boxes => annotated.map(b => Math.max(0, ...boxes.map(a => overlap(a,b))));
  console.log({index, candidates: candidates.length, bestCandidateIoU: best(candidates),
    finalBoxes: final.length, bestFinalIoU: best(final),
    maskIoUWithAnnotatedBoxes: evaluate(polygons.map(raster), masks)});
}
