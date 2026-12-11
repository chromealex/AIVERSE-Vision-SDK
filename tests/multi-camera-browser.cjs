const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');

async function exerciseCameras(panel, files) {
  const sources = panel.locator('.views .source');
  const canvases = panel.locator('.views canvas');
  const status = panel.locator('#status');
  const shared = panel.locator('#shared');
  const play = panel.locator('#play');
  await canvases.first().waitFor();
  assert.equal(await sources.count(), 1);
  assert.equal(await canvases.count(), 1);
  await panel.locator('#total').filter({hasText: /^3$/}).waitFor();
  assert.equal(await shared.textContent(), '0');

  async function calibrateAll(count) {
    await panel.locator('#calibrate').click();
    for (let i = 0; i < count; i++) {
      const canvas = canvases.nth(i);
      await canvas.scrollIntoViewIfNeeded();
      const bounds = await canvas.boundingBox();
      for (const [x, y] of [[.01, .01], [.99, .01], [.99, .99], [.01, .99]]) {
        await canvas.click({position: {x: x * bounds.width, y: y * bounds.height}});
      }
    }
  }

  async function verifyRecording(count) {
    for (let i = 0; i < count; i++) {
      await sources.nth(i).setInputFiles(path.resolve(files[i % files.length]));
    }
    const videos = panel.locator('video');
    await Promise.all(Array.from({length: count}, (_, i) =>
      videos.nth(i).evaluate(video => video.readyState >= 2 || new Promise((ok, fail) => {
        const timeout = setTimeout(() => fail(Error(
          'Video readiness ' + video.readyState + ', media error ' + (video.error?.message || 'none')
        )), 5000);
        const ready = () => {clearTimeout(timeout); ok()};
        video.addEventListener('loadeddata', ready, {once: true});
        video.addEventListener('error', () => {clearTimeout(timeout); fail(Error('Video decode failed'))}, {once: true});
      }))
    ));
    await calibrateAll(count);
    await play.click();
    await panel.locator('#clock').filter({hasText: /0\.[2-9]|[1-9]\d*\./}).waitFor();
    await play.click();
    await panel.locator('#restart').click();

    // Identical floor coordinates across inputs represent one reference parcel.
    const cameras = Array.from({length: count}, (_, i) =>
      Array.from({length: 100}, (_, j) => ({ms: 40*j, objects: [
        {localId: 7+i, category: 'Parcel', box: [.2,.3,.1,.2]}
      ]})));
    const upload = (rows) => panel.locator('#file').setInputFiles({
      name: 'annotations.json', mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify({cameras: rows}))
    });
    await upload(cameras);
    await panel.locator('#legend').filter({hasText: 'Parcel'}).waitFor();
    assert.equal(await panel.locator('#visible').textContent(), '1');
    assert.equal(await shared.textContent(), count === 1 ? '0' : '1');
    await upload(cameras.slice(1));
    await status.locator('xpath=self::*[contains(@class,"error")]').waitFor();
    console.log('Verified local video, calibration and detection import on', count, 'camera(s)');
  }

  if (files.length) await verifyRecording(1);
  for (let count = 2; count <= 3; count++) {
    await panel.locator('#add-camera').click();
    assert.equal(await canvases.count(), count);
    assert.equal(await sources.count(), count);
  }
  if (files.length) await verifyRecording(3);
  else await shared.filter({hasText: /^3$/}).waitFor();
}

module.exports = {exerciseCameras};
if (require.main === module) (async () => {
  const browser = await chromium.launch({channel: 'chrome'});
  try {
    const page = await browser.newPage({viewport: {width: 1450, height: 940}});
    const errors = [];
    page.setDefaultTimeout(7500);
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(pathToFileURL(path.resolve(process.env.PANEL || 'multi-camera.html')).href);
    await exerciseCameras(page, process.argv.slice(2));
    if (process.env.PREVIEW) await page.screenshot({path: process.env.PREVIEW});
    assert.deepEqual(errors, []);
    console.log('PASS');
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1});
