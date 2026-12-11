// Replay one mask-bearing MP4 at normal speed and time the panel's video callbacks.
// Usage: node parcel-panel-playback.cjs video.mp4 before.html after.html [more panels...]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

async function measure(page, panel, video, analysis) {
  await page.goto(pathToFileURL(panel).href);
  await page.evaluate(() => {
    if (!document.querySelector('#physical').hidden) document.querySelector('#closeTour').click();
    document.querySelector('#demo details').open = true;
  });
  await page.locator('#beltFile').setInputFiles(video);
  await page.waitForFunction(() => document.querySelector('#beltVideo').readyState >= 2);
  await page.locator('#beltAnalysis').setInputFiles(video + '.parcels.json');
  await page.waitForFunction(() => document.querySelector('#beltOffline').checked);
  await page.check('#beltMasks');
  await page.uncheck('#beltVolume');
  await page.selectOption('#beltSpeed', '1');
  const duration = await page.evaluate(() => {
    const video = document.querySelector('#beltVideo');
    const original = video.requestVideoFrameCallback.bind(video);
    window.parcelSample = {times: [], costs: [], before: video.getVideoPlaybackQuality()};
    video.requestVideoFrameCallback = cb => original((now, meta) => {
      const start = performance.now();
      cb(now, meta);
      window.parcelSample.times.push(Math.round(meta.mediaTime * 1e6));
      window.parcelSample.costs.push(performance.now() - start);
    });
    return video.duration;
  });
  await page.click('#beltPlay');
  await page.waitForFunction(() => document.querySelector('#beltVideo').ended, null,
                             {timeout: 10000 + Math.ceil(duration * 2000)});
  const result = await page.evaluate(() => {
    const {before, times, costs} = window.parcelSample;
    const after = document.querySelector('#beltVideo').getVideoPlaybackQuality();
    return {times, costs, dropped: after.droppedVideoFrames - before.droppedVideoFrames};
  });
  const expected = new Set(analysis.us);
  assert.ok(result.times.length && result.times.every(t => expected.has(t)), 'Unexpected media timestamps');
  const covered = new Set(result.times);
  const costs = result.costs.sort((a,b) => a-b);
  console.log(JSON.stringify({panel, sourceFrames: expected.size, callbackFrames: covered.size,
    missedAfterFirst: analysis.us.slice(1).filter(t => !covered.has(t)).length,
    decoderDrops: result.dropped, callbackP95ms: costs[Math.ceil(.95 * costs.length)-1]}));
}

async function main() {
  const [clip, ...panels] = process.argv.slice(2);
  assert.ok(clip && panels.length);
  const video = path.resolve(clip);
  const analysis = JSON.parse(fs.readFileSync(video + '.parcels.json'));
  assert.ok(analysis.masks?.some(row => row.some(runs => runs.length)), 'Expected parcel masks');
  const browser = await chromium.launch({channel: 'chrome'});
  try {
    for (const panel of panels) {
      const page = await browser.newPage();
      await measure(page, path.resolve(panel), video, analysis);
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
