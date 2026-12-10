// Run with Playwright and Google Chrome: node tests/warehouse-browser.cjs sample.mp4
const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const assert = require('node:assert/strict');

async function run() {
  assert.ok(process.argv[2], 'Provide a browser-playable reference video');
  const browser = await chromium.launch({ channel: 'chrome' });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 850 } });
    page.setDefaultTimeout(6000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    const el = selector => page.locator(selector);
    const click = selector => el(selector).click();
    const counts = async (racks, aisles) => {
      assert.equal(await el('#world .rack').count(), racks);
      assert.equal(await el('#world .rack .top').count(), racks);
      assert.equal(await el('#world .zone').count(), aisles);
    };
    const fit = async () => assert.equal(await page.evaluate(() =>
      document.documentElement.scrollWidth <= innerWidth), true, 'Horizontal page overflow');
    const corner = async (x, y) => {
      const box = await el('#floor').boundingBox();
      await el('#floor').click({ position: { x: x * box.width, y: y * box.height } });
    };
    await page.goto(pathToFileURL(path.resolve(__dirname, '../warehouse.html')).href);
    await click('#sampleCounts');
    assert.equal(await el('#origin').innerText(), 'Simulation SDK · synthetic');
    assert.equal(await el('#total').innerText(), '20 / 40 spaces occupied');
    await click('#defaultCounts');
    assert.equal(await el('#origin').innerText(), 'Synthetic minute counts');
    const upload = csv => el('#csv').setInputFiles({
      name: 'aisles.csv', mimeType: 'text/csv', buffer: Buffer.from(csv)
    });
    const data = ['minute,A,B,C,D', ...Array.from({ length: 60 }, (_, m) => m + ',1,2,3,4')].join('\n');
    await upload(data);
    await page.waitForFunction(() => document.querySelector('#origin').textContent === 'Imported CSV');
    assert.equal(await el('#total').innerText(), '10 / 40 spaces occupied');
    assert.equal(await el('#minute').getAttribute('max'), '59');
    await el('#minute').press('End');
    assert.match(await el('#notice').innerText(), /^10:01 forecast/);
    await upload(data.replace('1,2,3,4', '11,2,3,4'));
    await page.waitForFunction(() => document.querySelector('#csvStatus').textContent.startsWith('Import failed'));
    assert.equal(await el('#total').innerText(), '10 / 40 spaces occupied');
    await click('#reset');
    await click('#space');
    await el('#stage').waitFor();
    assert.equal(await el('#source3d').innerText(), 'Imported CSV');
    await counts(5, 4);
    await fit();
    const original = await el('#world').evaluate(n => n.style.transform);
    await el('#turn').press('ArrowRight');
    assert.notEqual(await el('#world').evaluate(n => n.style.transform), original);
    await el('#reference').setInputFiles(path.resolve(process.argv[2]));
    await page.waitForFunction(() => document.querySelector('#clip').readyState >= 2 &&
      !document.querySelector('#world').children.length);
    await click('#freeze');
    assert.ok(await el('#clip').evaluate(v => v.paused && v.videoWidth > 0));
    await counts(0, 0);
    await corner(.1, .2);
    await counts(0, 0);
    await corner(.8, .35);
    await counts(1, 0);
    await el('#kind').selectOption('zone');
    await corner(.8, .65);
    await counts(1, 0);
    await corner(.1, .4);
    await counts(1, 1);
    assert.match(await el('#world .zone').innerText(), /^A/);
    const minute = await el('#minute').inputValue();
    await click('#tick');
    assert.notEqual(await el('#minute').inputValue(), minute);
    await click('#space');
    await el('#demo').waitFor();
    await click('#switch');
    await page.frameLocator('#desk').locator('#play').waitFor();
    await click('#switch');
    await page.setViewportSize({ width: 375, height: 812 });
    await fit();
    await click('#space');
    await counts(1, 1);
    await fit();
    await click('#undo');
    await counts(1, 0);
    await click('#clear');
    await counts(0, 0);
    await el('#kind').selectOption('rack');
    await corner(.1, .25);
    await corner(.9, .4);
    await counts(1, 0);
    await click('#sample');
    await counts(5, 4);
    assert.ok(await el('#clip').isHidden());
    await fit();
    assert.deepEqual(errors, []);
    console.log('Sample data, CSV import, warehouse layout, local video, manual drawing, mode switching and narrow viewport passed.');
  } finally { await browser.close(); }
}

run().catch(e => { console.error(e); process.exitCode = 1; });
