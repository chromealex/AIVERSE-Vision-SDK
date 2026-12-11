// Exercise a real packaged Studio panel with a local multi-person CFR pose review.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');

async function review(zip, file) {
  const panel = execFileSync('unzip', ['-p', zip, 'vision-sdk/panel.html'], {encoding:'utf8'});
  const data = JSON.parse(fs.readFileSync(file, 'utf8'));
  const many = data.frames.findIndex(row => row[0] >= 2);
  assert.ok(many >= 0);
  const browser = await chromium.launch({channel:'chrome'});
  try {
    const page = await browser.newPage({viewport:{width:1280, height:880}});
    page.setDefaultTimeout(15000);
    await page.route('http://localhost/', route => route.fulfill({contentType:'text/html', body:'<!doctype html>'}));
    await page.goto('http://localhost/');
    await page.setContent('<iframe style="width:1200px;height:800px" sandbox="allow-scripts allow-downloads"></iframe>');
    await page.locator('iframe').evaluate((frame, html) => {frame.srcdoc = html}, panel);
    const shell = page.frameLocator('iframe');
    await shell.locator('#poses').click();
    const ui = shell.frameLocator('[title=poses]');
    await ui.locator('#files').setInputFiles(file);
    await ui.locator('#desk').waitFor();
    const status = await ui.locator('#status').textContent();
    const format = new Intl.NumberFormat('ru-RU',{maximumSignificantDigits:4});
    assert.ok(status.includes('Видео '+format.format(data.fps)+' кадр/с'));
    if (data.processingFps === undefined) assert.ok(!status.includes('Офлайн-обработка'));
    else assert.ok(status.includes('Офлайн-обработка '+format.format(data.processingFps)+' кадр/с'));
    const video = ui.locator('video');
    for (const index of [many, Math.min(many + 1, data.frames.length - 1), data.frames.length - 1, 0, many]) {
      await ui.locator('#seek').evaluate((range, i) => {
        range.value = i;
        range.dispatchEvent(new Event('input'));
      }, index);
      await video.evaluate(v => v.seeking ? new Promise(done => v.addEventListener('seeked', done, {once:true})) : null);
      assert.equal(await ui.locator('#count').textContent(), 'Поз в кадре · ' + data.frames[index][0]);
      assert.equal(await ui.locator('#frame').textContent(), 'Кадр ' + (index+1) + ' / ' + data.frames.length);
      assert.equal(await video.evaluate((v, fps) => Math.floor(v.currentTime * fps), data.fps), index);
    }
    await ui.locator('#rate').selectOption('.5');
    await ui.locator('#seek').evaluate(range => {
      range.value = 0;
      range.dispatchEvent(new Event('input'));
    });
    await video.evaluate(v => v.seeking ? new Promise(done => v.addEventListener('seeked', done, {once:true})) : null);
    const target = Math.min(20, data.frames.length - 2);
    assert.ok(target > 0);
    const capture = video.evaluate((v, {fps, target}) => new Promise(resolve => {
      const timeout = setTimeout(() => resolve([]), 12000);
      const samples = [];
      function tick(_, info) {
        if (!v.paused) {
          samples.push([Math.round(info.mediaTime * fps), Number(document.querySelector('#seek').value)]);
        }
        if (samples.length < target) v.requestVideoFrameCallback(tick);
        else {clearTimeout(timeout); resolve(samples)}
      }
      v.requestVideoFrameCallback(tick);
    }), {fps:data.fps, target});
    await ui.locator('#play').click();
    const samples = await capture;
    await ui.locator('#play').click();
    assert.ok(new Set(samples.map(row => row[0])).size >= Math.ceil(target * .75));
    console.log(JSON.stringify({clip:data.clip, multiPersonFrame:many+1, samples}));
    for (const [presented, indicated] of samples) assert.equal(indicated, presented);
  } finally { await browser.close(); }
}
review(...process.argv.slice(2)).catch(err => {console.error(err); process.exitCode = 1});
