const {chromium}=require('playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const video=path.resolve(process.argv[2]),json=video+'.parcels.json';
const data=JSON.parse(fs.readFileSync(json));
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
  const page=await browser.newPage();
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.resolve(process.argv[3]||'warehouse.html')).href);
  if(await page.locator('#physical').isVisible())await page.evaluate(()=>document.querySelector('#closeTour').click());
  const tab=page.locator('#demo details summary').first();
  if(await tab.count())await tab.click();
  const file=page.locator('#beltFile'),analysis=page.locator('#beltAnalysis');
  await file.setInputFiles(video);
  await page.waitForFunction(()=>document.querySelector('#beltVideo').readyState>=2);
  const mismatch={name:'wrong.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...data,sha256:'bad'}))};
  await analysis.setInputFiles(mismatch);
  await page.waitForFunction(()=>document.querySelector('#beltMessage').textContent.includes('Проверьте файл'));
  assert.ok(await page.locator('#beltUse').isHidden());
  await analysis.setInputFiles(json);
  await page.waitForFunction(()=>document.querySelector('#beltOffline').checked);
  const indexes=[data.frames.findIndex((r,i)=>i>0&&r.length>=2),data.frames.findIndex((r,i)=>i>0&&!r.length)];
  assert.ok(indexes.every(i=>i>0));
  for(const i of [...indexes,indexes[0]]){
   const t=(data.us[i]+1000)/1e6;
   await page.evaluate(t=>{document.querySelector('#beltVideo').currentTime=t},t);
   await page.waitForFunction(()=>!document.querySelector('#beltVideo').seeking);
   assert.equal(await page.innerText('#beltCount'),'В кадре: '+data.frames[i].length);
  }
  await page.check('#beltCluster');
  assert.equal(await page.isChecked('#beltOffline'),false);
  await page.check('#beltOffline');
  assert.equal(await page.isChecked('#beltCluster'),false);
  await page.fill('#beltActual','2');await page.click('#beltSave');
  const [download]=await Promise.all([page.waitForEvent('download'),page.click('#beltExport')]);
  assert.match(fs.readFileSync(await download.path(),'utf8'),/,dino,/);
  // Feed only the first and last display callbacks of a known crossing.
  await page.evaluate(()=>{document.querySelector('#beltVideo').currentTime=0});
  await page.waitForFunction(()=>!document.querySelector('#beltVideo').seeking);
  await page.uncheck('#beltOffline');
  const sparse={...data,us:[0,100000,200000,300000,400000,500000,600000],
    frames:[80,100,120,140,160,180,200].map(x=>[[x,12,40,28]])};
  await analysis.setInputFiles({name:'sparse.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(sparse))});
  await page.waitForFunction(()=>document.querySelector('#beltOffline').checked&&document.querySelector('#beltNumbers').textContent.includes('№1')&&document.querySelector('#beltCount').textContent==='В кадре: 1');
  const passes=await page.evaluate(async()=>{
    const v=document.querySelector('#beltVideo');
    const original=v.requestVideoFrameCallback;
    let callback;
    v.requestVideoFrameCallback=fn=>{callback=fn;return 0};
    await v.play();
    callback(0,{mediaTime:.6});
    v.pause();
    v.requestVideoFrameCallback=original;
    return document.querySelector('#beltPasses').textContent;
  });
  assert.equal(passes,'Прошло: 1');
  await page.evaluate(()=>{document.querySelector('#beltVideo').currentTime=.6});
  await page.waitForFunction(()=>!document.querySelector('#beltVideo').seeking);
  assert.equal(await page.innerText('#beltPasses'),'Прошло: 0');
  await file.setInputFiles(path.join(path.dirname(video),'SICK.webm'));
  assert.equal(await page.isChecked('#beltOffline'),false);
  assert.ok(await page.locator('#beltUse').isHidden());
  assert.deepEqual(errors,[]);
  console.log('Verified hash rejection, valid import, seek, empty frames, CSV, skipped callbacks, counter and source reset');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
