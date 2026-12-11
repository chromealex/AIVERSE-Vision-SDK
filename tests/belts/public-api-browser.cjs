// Confirm a browser loads the installed ESM artifact and renders the same instance IDs as Node.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const crypto = require('node:crypto');
const {createRequire} = require('node:module');
const {chromium} = require('playwright');

async function run(consumer, dataset) {
  const local = createRequire(path.resolve(consumer, 'package.json'));
  const api = local('@aiverse/vision-sdk');
  const esm = fs.readFileSync(path.join(path.dirname(local.resolve('@aiverse/vision-sdk')), 'index.mjs'));
  const names = JSON.parse(fs.readFileSync(path.join(dataset, 'names.json')));
  const rgb = fs.readFileSync(path.join(dataset, 'test.rgb'));
  const stride = 304*304*3;
  assert.equal(rgb.length, names.length*stride);
  const routes = new Map([
    ['/', ['text/html', '<!doctype html><title>Vision integration test</title>']],
    ['/sdk.mjs', ['text/javascript', esm]]
  ]);
  const expected = [];
  for (let i=0; i<names.length; i++) {
    const bytes = rgb.subarray(i*stride, (i+1)*stride);
    routes.set('/frame/'+i, ['application/octet-stream', bytes]);
    const {objects, owners} = api.segmentParcels(bytes, 3);
    expected.push({objects, hash:crypto.createHash('sha256').update(owners).digest('hex')});
  }
  const server = http.createServer((req, res) => {
    const route = routes.get(req.url);
    if (!route) { res.writeHead(404).end(); return; }
    res.writeHead(200, {'Content-Type':route[0]}).end(route[1]);
  });
  await new Promise((resolve,reject) => server.once('error',reject).listen(0,'127.0.0.1',resolve));
  let browser;
  try {
    browser = await chromium.launch({executablePath:process.env.CHROME_BIN || undefined});
    const page = await browser.newPage();
    await page.goto('http://127.0.0.1:'+server.address().port);
    const results = await page.evaluate(async count => {
      const {segmentParcels} = await import('/sdk.mjs');
      const rows = [];
      for (let i=0; i<count; i++) {
        const pixels = new Uint8Array(await (await fetch('/frame/'+i)).arrayBuffer());
        const {objects, owners} = segmentParcels(pixels, 3);
        const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', owners));
        rows.push({objects, hash:Array.from(bytes, b=>b.toString(16).padStart(2,'0')).join('')});
      }
      return rows;
    }, names.length);
    assert.deepEqual(results, expected);
    console.log(JSON.stringify({browser:browser.version(), frames:names.length,
      objects:results.reduce((n,r)=>n+r.objects.length,0), identical:true}));
  } finally {
    try { if (browser) await browser.close(); } finally { server.close(); }
  }
}

run(...process.argv.slice(2)).catch(error => {console.error(error);process.exitCode=1;});
