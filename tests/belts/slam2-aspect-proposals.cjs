// Fixed-camera-independent views spanning the full width of this 16:9 conveyor clip.
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {multiSizeParcelBoxes, denseParcelCandidates, parcelMasks} = require('./dense-model.cjs');
const {frames} = require('./slam2-visible-reference.json');
const {evaluate, raster} = require('./mask-metrics.cjs');
const file = process.argv[2];
if (createHash('sha256').update(readFileSync(file)).digest('hex') !==
    '688d4ad4f24240153d1b75089f1fbf5480135347472e827ff40b0289e25bf948')
  throw Error('Expected the pinned SLAM-2 recording');

const size = 304, width = 540;
for (const {index, polygons} of frames) {
  const rgb = execFileSync('ffmpeg', ['-v','error','-i',file,'-vf',
    'select=eq(n\\,' + index + '),scale=' + width + ':' + size,
    '-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-']);
  if (rgb.length !== width * size * 3) throw Error('Incomplete frame');
  const predictions = [], rawBoxes = [];
  for (const left of [0, width - size]) {
    const crop = Buffer.alloc(size * size * 3);
    for (let y = 0; y < size; y++) {
      const start = (y * width + left) * 3;
      rgb.copy(crop, y * size * 3, start, start + size * 3);
    }
    const boxes = multiSizeParcelBoxes(crop,size,size,3);
    const owner = parcelMasks(crop,size,size,boxes,3);
    const masks = boxes.map(() => new Set());
    for (let x = 0; x < size; x++) {
      const sourceX = Math.floor((x + .5) * width / size) - left;
      if (sourceX < 0 || sourceX >= size) continue;
      for (let y = 0; y < size; y++) {
        const id = owner[y * size + sourceX];
        if (id) masks[id - 1].add(y * size + x);
      }
    }
    predictions.push(...masks);
    for (const b of denseParcelCandidates(crop,size,size,3)) {
      const x = (left + b.x) * size / width, r = x + b.w * size / width;
      rawBoxes.push(new Set(raster([x,b.y,r,b.y,r,b.y+b.h,x,b.y+b.h])));
    }
  }
  const reference = polygons.map(raster);
  const hits = items => evaluate(reference,items).filter(score => score >= .5);
  console.log({index, candidates:rawBoxes.length, candidatePolygonHits:hits(rawBoxes),
    masks:predictions.length, maskHits:hits(predictions)});
}
