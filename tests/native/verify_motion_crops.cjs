// Inputs are whole-frame motion proposals on the 360 x 202 evaluation raster.
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {consistentCartonPatch, cartonPatchScore} = require('../belts/dense-model.cjs');
const rows = JSON.parse(fs.readFileSync(0, 'utf8'));
const select = rows.map(row => 'eq(n\\,'+row.frame+')').join('+');
const fps = process.argv[3] ?? '25';
if (!['25','50'].includes(fps)) throw Error('Expected 25 or 50 Hz');
const stride = 304*304*3;
const raw = execFileSync('ffmpeg', ['-v','error','-i',process.argv[2],'-map','0:v:0','-vf',
  'fps='+fps+',select='+select+',scale=304:304','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'],
  {maxBuffer:stride*(rows.length+1)});
if (raw.length !== rows.length*stride) throw Error('Missing verifier frame');
for (const [i,row] of rows.entries()) {
  const pixels = raw.subarray(i*stride,(i+1)*stride);
  row.boxes = row.boxes.filter(([x,y,w,h]) => {
    const box = {x:x*304/360,y:y*304/202,w:w*304/360,h:h*304/202};
    return consistentCartonPatch(box, (fx,fy) => cartonPatchScore(pixels,3,box,fx,fy));
  });
}
console.log(JSON.stringify(rows));
