// Replay one mask-bearing MP4 at normal speed and time the panel's video callbacks.
// Usage: node parcel-panel-playback.cjs [--volume] [--live-single|--live-multi] video.mp4 panel.html|panel.zip [more panels...]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium, webkit} = require('playwright');

function launchBrowser() {
  const name = process.env.PARCEL_BROWSER || 'chrome';
  if (name === 'webkit') return webkit.launch();
  assert.equal(name, 'chrome', 'Expected PARCEL_BROWSER=chrome or webkit');
  return chromium.launch({channel: 'chrome'});
}

async function openPanel(page, panel) {
  if (!panel.endsWith('.zip')) {
    await page.goto(pathToFileURL(panel).href);
    return page;
  }
  const html = require('node:child_process').execFileSync('unzip', ['-p', panel, 'vision-sdk/panel.html'],
    {encoding: 'utf8', maxBuffer: 8 * 1024 * 1024});
  await page.route('http://localhost/', route => route.fulfill({contentType: 'text/html',
    body: '<iframe style="width:1000px;height:720px" sandbox="allow-scripts allow-downloads"></iframe>'}));
  await page.goto('http://localhost/');
  await page.locator('iframe').evaluate((frame, html) => { frame.srcdoc = html; }, html);
  const shell = page.frameLocator('iframe');
  await shell.locator('nav summary').click();
  await shell.locator('nav #parcels').click();
  const element = await shell.locator('iframe[title=warehouse]').elementHandle();
  return element.contentFrame();
}

// Diagnostic control for video-to-canvas sampling; keep the display canvas untouched.
async function installSamplingControl(frame) {
  if (process.env.PARCEL_SAMPLE !== 'native-canvas') return;
  await frame.evaluate(() => {
    const source = document.createElement('canvas');
    const ctx = source.getContext('2d',{willReadFrequently:true});
    const proto = CanvasRenderingContext2D.prototype;
    const draw = proto.drawImage;
    proto.drawImage = function(image, ...args) {
      if (image instanceof HTMLVideoElement && this.canvas.width === 304 && this.canvas.height === 304 &&
          args.length === 4 && args[2] === 304 && args[3] === 304) {
        if (source.width !== image.videoWidth || source.height !== image.videoHeight) {
          source.width = image.videoWidth;
          source.height = image.videoHeight;
        }
        draw.call(ctx,image,0,0);
        return draw.call(this,source,...args);
      }
      return draw.call(this,image,...args);
    };
  });
}

async function measure(host, panel, video, analysis, volume, mode, inventory) {
  const page = await openPanel(host, panel);
  await page.locator('#beltVideo').waitFor({state: 'attached'});
  await page.evaluate(() => {
    if (!document.querySelector('#physical').hidden) document.querySelector('#closeTour').click();
    document.querySelector('#demo details').open = true;
  });
  await installSamplingControl(page);
  await page.locator('#beltFile').setInputFiles(video);
  await page.waitForFunction(() => document.querySelector('#beltVideo').readyState >= 2);
  if (mode !== 'imported') {
    if (mode === 'multi') await page.check('#beltMultiSize');
    else {
      await page.check('#beltSingle');
      await page.check('#beltQuality');
    }
    assert.equal(await page.isChecked('#beltOffline'), false);
  } else {
    await page.locator('#beltAnalysis').setInputFiles(video + '.parcels.json');
    await page.waitForFunction(() => document.querySelector('#beltOffline').checked);
  }
  await page.check('#beltMasks');
  await page.setChecked('#beltVolume', volume);
  await page.check('#beltOverlay');
  await page.selectOption('#beltSpeed', '1');
  const duration = await page.evaluate(() => {
    const video = document.querySelector('#beltVideo');
    const original = video.requestVideoFrameCallback.bind(video);
    window.parcelSample = {times: [], counts: [], costs: [], before: video.getVideoPlaybackQuality()};
    video.requestVideoFrameCallback = cb => original((now, meta) => {
      const start = performance.now();
      cb(now, meta);
      window.parcelSample.times.push(Math.round(meta.mediaTime * 1e6));
      window.parcelSample.costs.push(performance.now() - start);
      window.parcelSample.counts.push(document.querySelector('#beltCount').textContent);
    });
    return video.duration;
  });
  await page.click('#beltPlay');
  await page.waitForFunction(() => document.querySelector('#beltVideo').ended, null,
                             {timeout: 10000 + Math.ceil(duration * 2000)});
  const result = await page.evaluate(() => {
    const {before, times, costs, counts} = window.parcelSample;
    const after = document.querySelector('#beltVideo').getVideoPlaybackQuality();
    return {times, costs, counts, panelFps:document.querySelector('#beltFps')?.textContent, dropped: after.droppedVideoFrames - before.droppedVideoFrames};
  });
  if (result.panelFps !== undefined && duration >= 2 && result.times.length >= 2) {
    assert.match(result.panelFps, /^[0-9]+\.[0-9] FPS$/);
    assert.ok(parseFloat(result.panelFps) > 0);
  }
  const expected = new Set(analysis.us);
  assert.ok(result.times.length && result.times.every(t => expected.has(t)), 'Unexpected media timestamps');
  const countsByTime = new Map(analysis.us.map((t, i) => [t, analysis.frames[i].length]));
  const counts = result.counts.map(label => {
    assert.match(label, /^В кадре: \d+$/);
    return Number(label.split(': ')[1]);
  });
  const matchingExport = result.times.filter((t, i) => counts[i] === countsByTime.get(t)).length;
  if (mode === 'imported') assert.equal(matchingExport, result.times.length, 'Mismatch with imported parcel count');
  const covered = new Set(result.times);
  const costs = result.costs.sort((a,b) => a-b);
  console.log(JSON.stringify({panel, volume, mode, panelFps:result.panelFps, matchingExport,
    matchingInventory: inventory ? counts.filter(n => n === inventory.cartons).length : undefined,
    displayedCounts: [...new Set(counts)].sort((a,b) => a-b), sourceFrames: expected.size, callbackFrames: covered.size,
    missedAfterFirst: analysis.us.slice(1).filter(t => !covered.has(t)).length,
    decoderDrops: result.dropped, callbackP95ms: costs[Math.ceil(.95 * costs.length)-1]}));
}

async function main() {
  const args = process.argv.slice(2);
  const volume = args.includes('--volume');
  const liveSingle = args.includes('--live-single');
  const liveMulti = args.includes('--live-multi');
  assert.ok(!(liveSingle && liveMulti), 'Choose one live detector');
  const mode = liveMulti ? 'multi' : liveSingle ? 'single' : 'imported';
  const [clip, ...panels] = args.filter(arg => !['--volume','--live-single','--live-multi'].includes(arg));
  assert.ok(clip && panels.length);
  const video = path.resolve(clip);
  const analysis = JSON.parse(fs.readFileSync(video + '.parcels.json'));
  assert.ok(analysis.masks?.some(row => row.some(runs => runs.length)), 'Expected parcel masks');
  const reference = require('./sorting-demo-reference.json');
  const digest = require('node:crypto').createHash('sha256');
  for await (const chunk of fs.createReadStream(video)) digest.update(chunk);
  const clipHash = digest.digest('hex');
  assert.equal(analysis.sha256, clipHash, 'Review belongs to another video');
  const inventory = reference.sha256 === clipHash ? reference.inventory : null;
  const browser = await launchBrowser();
  try {
    for (const panel of panels) {
      const page = await browser.newPage();
      await measure(page, path.resolve(panel), video, analysis, volume, mode, inventory);
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
module.exports = {openPanel,launchBrowser,installSamplingControl};
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });
