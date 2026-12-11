// Replay the exact detector raster independently to separate video sampling from inference.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {createHash} = require('node:crypto');
const {launchBrowser,openPanel} = require('./parcel-panel-playback.cjs');
const {multiSizeParcelBoxes} = require('./dense-model.cjs');
const reference = require('./sorting-demo-reference.json');

async function main() {
  const [video, panel] = process.argv.slice(2);
  assert.equal(createHash('sha256').update(fs.readFileSync(video)).digest('hex'), reference.sha256);
  const browser = await launchBrowser();
  try {
    const frame = await openPanel(await browser.newPage(), panel);
    await frame.locator('#beltFile').setInputFiles(video);
    await frame.locator('#beltPlay:enabled').waitFor();
    await frame.check('#beltMultiSize');
    for (const {index} of [...reference.frames,...reference.errorReview]) {
      const result = await frame.evaluate(async index => {
        const video = document.querySelector('#beltVideo');
        await new Promise(resolve => {
          video.addEventListener('seeked', resolve, {once:true});
          video.currentTime = (index+.5)/30;
        });
        const proto = CanvasRenderingContext2D.prototype;
        const read = proto.getImageData;
        let pixels;
        proto.getImageData = function(...args) {
          const image = read.apply(this,args);
          if(image.width === 304 && image.height === 304) pixels = image.data;
          return image;
        };
        try { document.querySelector('#beltMasks').dispatchEvent(new Event('change')); }
        finally { proto.getImageData = read; }
        if(!pixels) throw Error('Missing 304-square detector input');
        let raw='';
        for(let i=0;i<pixels.length;i+=4096) raw+=String.fromCharCode(...pixels.subarray(i,i+4096));
        return {rgba:btoa(raw), label:document.querySelector('#beltCount').textContent};
      }, index);
      const pixels = Buffer.from(result.rgba,'base64');
      assert.equal(pixels.length,304*304*4);
      const count = multiSizeParcelBoxes(pixels,304,304,4).length;
      assert.equal(result.label,'В кадре: '+count);
      console.log(JSON.stringify({index,count,rgbaSHA256:createHash('sha256').update(pixels).digest('hex')}));
    }
  } finally { await browser.close(); }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
