// Replay the exact detector raster independently to separate video sampling from inference.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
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
        function encode(data) {
          let raw='';
          for(let i=0;i<data.length;i+=4096) raw+=String.fromCharCode(...data.subarray(i,i+4096));
          return btoa(raw);
        }
        const full=document.createElement('canvas');
        full.width=video.videoWidth; full.height=video.videoHeight;
        const ctx=full.getContext('2d',{willReadFrequently:true});
        ctx.drawImage(video,0,0);
        const source=ctx.getImageData(0,0,full.width,full.height);
        return {nativeSize:encode(source.data), rgba:encode(pixels), label:document.querySelector('#beltCount').textContent};
      }, index);
      const pixels = Buffer.from(result.rgba,'base64');
      assert.equal(pixels.length,304*304*4);
      const count = multiSizeParcelBoxes(pixels,304,304,4).length;
      assert.equal(result.label,'В кадре: '+count);
      const full = Buffer.from(result.nativeSize,'base64');
      assert.equal(full.length,640*480*4);
      const first=Math.max(0,index-1), last=Math.min(reference.inventory.frames-1,index+1);
      const decoded=execFileSync('ffmpeg',['-v','error','-i',video,'-vf',
        'select=between(n\\,'+first+'\\,'+last+')','-fps_mode','passthrough',
        '-frames:v',String(last-first+1),'-pix_fmt','rgba','-f','rawvideo','-'],{maxBuffer:full.length*3+1024});
      assert.equal(decoded.length,full.length*(last-first+1));
      const rgbErrors=[];
      for(let j=first;j<=last;j++){
        let error=0;
        const start=(j-first)*full.length;
        for(let k=0;k<full.length;k+=4)for(let c=0;c<3;c++)
          error+=Math.abs(full[k+c]-decoded[start+k+c]);
        rgbErrors.push({index:j,meanAbsoluteError:error/(640*480*3)});
      }
      console.log(JSON.stringify({index,count,rgbErrors,rgbaSHA256:createHash('sha256').update(pixels).digest('hex')}));
    }
  } finally { await browser.close(); }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
