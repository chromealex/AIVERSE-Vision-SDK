// Feed identical decoded frames to both canvas implementations, bypassing video decoding.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {launchBrowser} = require('./parcel-panel-playback.cjs');
const {multiSizeParcelBoxes} = require('./dense-model.cjs');
const reference = require('./sorting-demo-reference.json');

async function main() {
  const [video, option] = process.argv.slice(2);
  assert.ok(option === undefined || option === '--all');
  const indices = option === '--all' ? Array.from({length:reference.inventory.frames}, (_,i)=>i) :
    [...reference.frames,...reference.errorReview].map(frame=>frame.index);
  const digest = bytes => createHash('sha256').update(bytes).digest('hex');
  assert.equal(digest(fs.readFileSync(video)), reference.sha256);
  const browser = await launchBrowser();
  try {
    const page = await browser.newPage();
    for (const index of indices) {
      const raw = execFileSync('ffmpeg',['-v','error','-i',video,'-vf','select=eq(n\\,'+index+')',
        '-frames:v','1','-pix_fmt','rgba','-f','rawvideo','-'], {maxBuffer: 2*1024*1024});
      assert.equal(raw.length,640*480*4);
      const encoded = await page.evaluate(input => {
        const rgba = Uint8ClampedArray.from(atob(input), ch => ch.charCodeAt(0));
        const source = document.createElement('canvas');
        source.width=640; source.height=480;
        const src = source.getContext('2d',{willReadFrequently:true});
        src.putImageData(new ImageData(rgba,640,480),0,0);
        const target = document.createElement('canvas');
        target.width=target.height=304;
        const ctx = target.getContext('2d',{willReadFrequently:true});
        ctx.drawImage(source,0,0,304,304);
        const pixels = ctx.getImageData(0,0,304,304).data;
        let output='';
        for(let i=0;i<pixels.length;i+=4096) output+=String.fromCharCode(...pixels.subarray(i,i+4096));
        return btoa(output);
      },raw.toString('base64'));
      const pixels=Buffer.from(encoded,'base64');
      assert.equal(pixels.length,304*304*4);
      console.log(JSON.stringify({index, inputSHA256:digest(raw), scaledSHA256:digest(pixels),
        count:multiSizeParcelBoxes(pixels,304,304,4).length}));
    }
  } finally {await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
