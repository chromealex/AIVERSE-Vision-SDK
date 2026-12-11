// Score the contours actually drawn by the packaged panel on the sorting review.
const assert = require('node:assert/strict');
const {sortingVideo} = require('./sorting-video-fixture.cjs');
const reference = require('./sorting-demo-reference.json');
const {openPanel,launchBrowser,installSamplingControl} = require('./parcel-panel-playback.cjs');
const {installNV12Control} = require('./sorting-nv12-control.cjs');
const {raster, evaluate} = require('./mask-metrics.cjs');

async function seek(page, time) {
  return page.evaluate(async time => {
    const video = document.querySelector('#beltVideo');
    await new Promise(resolve => {
      video.addEventListener('seeked', resolve, {once:true});
      video.currentTime = time;
    });
    if(window.prepareParcelTestRaster) await window.prepareParcelTestRaster();
  }, time);
}

async function capture(page, time) {
  await seek(page,time);
  return page.evaluate(() => {
    const canvas = document.querySelector('#beltScreen');
    const ctx = canvas.getContext('2d');
    const paths = [];
    const fill = ctx.fill;
    ctx.fill = function(path, rule) {
      if (rule === 'evenodd') paths.push(path);
      return fill.apply(this, arguments);
    };
    try {
      document.querySelector('#beltMasks').dispatchEvent(new Event('change'));
    } finally { ctx.fill = fill; }
    const video = document.querySelector("#beltVideo");
    const ratio = video.videoWidth / video.videoHeight;
    const width = Math.min(canvas.width, canvas.height * ratio), height = width / ratio;
    const target = document.createElement('canvas');
    target.width = target.height = 304;
    const ink = target.getContext('2d', {willReadFrequently:true});
    const masks = paths.map(path => {
      ink.resetTransform();
      ink.clearRect(0, 0, 304, 304);
      ink.scale(304 / width, 304 / height);
      ink.translate(-(canvas.width-width)/2, -(canvas.height-height)/2);
      ink.fill(path, 'evenodd');
      const rgba = ink.getImageData(0,0,304,304).data;
      const pixels = [];
      for (let i=0; i<rgba.length; i+=4) if (rgba[i+3]>=128) pixels.push(i/4);
      return pixels;
    });
    const label = document.querySelector('#beltCount').textContent;
    return {masks,label};
  });
}

async function main() {
  const [video, panel, mode = 'single', color] = process.argv.slice(2);
  const input = sortingVideo(video,color);
  assert.ok(['single','multi'].includes(mode));
  const browser = await launchBrowser();
  try {
    const page = await openPanel(await browser.newPage(), panel);
    await installSamplingControl(page);
    await page.locator('#beltFile').setInputFiles(input);
    await page.locator('#beltPlay:enabled').waitFor();
    if (['nv12-limited','nv12-full'].includes(process.env.PARCEL_SAMPLE))
      await installNV12Control(page, process.env.PARCEL_SAMPLE === 'nv12-full');
    if (mode === 'multi') await page.check('#beltMultiSize');
    else {
      await page.check('#beltSingle');
      await page.check('#beltQuality');
    }
    await page.check('#beltMasks');
    await page.uncheck('#beltVolume');
    const {frames: frameCount, cartons} = reference.inventory;
    const histogram = {}, counts=[];
    for (let index=0; index<frameCount; index++) {
      await seek(page, (index+.5)/30);
      const label = await page.locator('#beltCount').textContent();
      const count = Number(/^В кадре: (\d+)$/.exec(label)[1]);
      counts.push(count);
      histogram[count] = (histogram[count] || 0) + 1;
    }
    console.log(JSON.stringify({mode, color, frameCount, exact:histogram[cartons] || 0, histogram, counts}));
    for (const [split, frames] of [['fixed',reference.frames], ['errorReview',reference.errorReview]]) {
      for (const {index,polygons} of frames) {
        const {masks,label} = await capture(page, (index+.5)/30);
        const count = Number(/^В кадре: (\d+)$/.exec(label)[1]);
        assert.ok(masks.length <= count);
        const detected = polygons.map(() => false);
        const scores = evaluate(polygons.map(raster), masks.map(p => new Set(p)), detected);
        console.log(JSON.stringify({mode,split,index,count,contours:masks.length,
          matched:detected.filter(Boolean).length, truthMatched:detected, maskIoUs:scores}));
      }
    }
  } finally { await browser.close(); }
}
module.exports = {capture};
if(require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });
