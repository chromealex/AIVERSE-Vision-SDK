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
  await file.setInputFiles(path.join(path.dirname(video),'SICK.webm'));
  assert.equal(await page.isChecked('#beltOffline'),false);
  assert.ok(await page.locator('#beltUse').isHidden());
  assert.deepEqual(errors,[]);
  console.log('Verified hash rejection, valid import, seek, empty frames, CSV and source reset');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
