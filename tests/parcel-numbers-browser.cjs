// Pass the path to the single, moving parcel fixture documented in README.
const {chromium}=require('playwright'),assert=require('node:assert/strict');
const path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
  const page=await browser.newPage({viewport:{width:1160,height:940}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  page.setDefaultTimeout(30000);
  await page.goto(pathToFileURL(path.resolve(process.argv[3]||'warehouse.html')).href);
  if(await page.locator('#demo details summary').count())await page.locator('#demo details summary').first().click();
  await page.setInputFiles('#beltFile',path.resolve(process.argv[2]));
  await page.waitForFunction(()=>!document.querySelector('#beltPlay').disabled);
  await page.selectOption('#beltSpeed','.5');
  await page.click('#beltPlay');
  for(const time of [.4,1.3,3.4,4.1]){
   await page.waitForFunction(t=>document.querySelector('#beltVideo').currentTime>=t,time);
   const id=await page.innerText('#beltNumbers'),total=await page.innerText('#beltPasses');
   console.log(time,id,total);
   assert.equal(id,'Видимые номера №1'+(time>3?' ✓':''));
   assert.equal(total,'Прошло: '+Number(time>3));
  }
  await page.click('#beltPlay');
  await page.uncheck('#beltOverlay');await page.check('#beltOverlay');
  assert.equal(await page.innerText('#beltPasses'),'Прошло: 1');
  if(process.argv[4])await page.locator('#parcelLab').screenshot({path:process.argv[4]});
  await page.selectOption('#beltAxis','y');
  assert.equal(await page.innerText('#beltPasses'),'Прошло: 0');
  await page.check('#beltDense');assert.ok(await page.locator('#beltGate').isHidden());
  await page.uncheck('#beltDense');
  await page.click('#beltReset');assert.equal(await page.innerText('#beltPasses'),'Прошло: 0');
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
