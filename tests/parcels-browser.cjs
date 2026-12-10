const {chromium}=require('playwright'),assert=require('node:assert/strict');
const path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const dir=path.resolve(process.argv[2]);
 const b=await chromium.launch({channel:'chrome'});
 try{
  const p=await b.newPage({viewport:{width:1080,height:950}});
  p.setDefaultTimeout(120000);
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto(pathToFileURL(path.join(dir,'Parcel-Demo.html')).href);
  const examples=[['SLAM',2.5],['SICK',5],['Fanuc',5],['SLAM-2',2],['Fanuc-2',2]];
  if(await p.locator('#beltCamera option[value="Printed"]').count())examples.push(['Printed',12.5]);
  for(const [name,time] of examples){
   await p.selectOption('#beltCamera',name);
   await p.waitForFunction(()=>!document.querySelector('#beltPlay').disabled);
   await p.click('#beltPlay');
   await p.waitForFunction(()=>document.querySelector('#beltVideo').currentTime>.25);
   await p.click('#beltPlay');
   await p.locator('#beltSeek').evaluate((e,t)=>{e.value=t;e.dispatchEvent(new Event('input'))},time);
   await p.waitForFunction(t=>{const v=document.querySelector('#beltVideo');return !v.seeking&&Math.abs(v.currentTime-t)<.05},time);
   await p.waitForTimeout(100);
   if(name==='SLAM'){
    const rendered=()=>p.locator('#beltScreen').evaluate(c=>c.toDataURL());
    const full=await rendered();
    assert.equal(await p.innerText('#beltCount'),'В кадре: 3');
    const ids=await p.innerText('#beltNumbers');
    await p.uncheck('#beltVolume');assert.notEqual(await rendered(),full);
    assert.equal(await p.innerText('#beltNumbers'),ids);
    const flat=await rendered();
    await p.uncheck('#beltOverlay');
    assert.notEqual(await rendered(),flat);
    assert.ok(await p.locator('#beltVolume').isEnabled());
    await p.check('#beltVolume');
    assert.notEqual(await rendered(),full);
    await p.check('#beltOverlay');assert.equal(await rendered(),full);
    await p.uncheck('#beltMasks');
    assert.equal(await p.innerText('#beltNumbers'),ids);
    await p.check('#beltMasks');assert.equal(await rendered(),full);
    const actual=p.locator('#beltActual'),save=p.locator('#beltSave');
    await actual.fill('0.5');assert.ok(await save.isDisabled());
    await actual.fill('0');await save.click();
    assert.match(await p.innerText('#beltSummary'),/из 1/);
    const count=Number((await p.innerText('#beltCount')).split(' ').pop());
    await actual.fill(String(count+2));await save.click();
    assert.match(await p.innerText('#beltSummary'),/0 из 1 .*Занижено 1 .*2[.]00/);
    const [download]=await Promise.all([p.waitForEvent('download'),p.click('#beltExport')]);
    const csv=require('node:fs').readFileSync(await download.path(),'utf8').trim().split(/\r?\n/);
    assert.equal(csv.length,2);
    const estimate=await p.innerText('#beltEstimate');
    const adjusted=Number(estimate.match(/С поправкой на свет (\d+)/)[1]);
    assert.equal(csv[1],['SLAM',2500,count,count+2,-2,adjusted,adjusted-count-2,'boxes','','','',''].join(','));
    await p.check('#beltDense');
    assert.ok(await p.locator('#beltOverlay').isDisabled());
    assert.match(await p.innerText('#beltCount'),/^Оценка: [0-9]+$/);
    await actual.fill('8');await save.click();
    assert.match(await p.innerText('#beltSummary'),/из 1/);
    const [both]=await Promise.all([p.waitForEvent('download'),p.click('#beltExport')]);
    const lines=require('node:fs').readFileSync(await both.path(),'utf8').trim().split(/\r?\n/);
    assert.equal(lines.length,3);assert.match(lines[2],/,,,dense,0,,,$/);
    for(const t of [0,1.1,3.7,4.8,5.9,7.1]){
      await p.locator('#beltSeek').evaluate((e,t)=>{e.value=t;e.dispatchEvent(new Event('input'))},t);
      await p.waitForFunction(t=>{const v=document.querySelector('#beltVideo');return !v.seeking&&Math.abs(v.currentTime-t)<.05&&!document.querySelector('#beltActual').disabled},t);
      if(t===7.1)assert.match(await p.innerText('#beltCount'),/После калибровки/);
      await actual.fill('8');await save.click();
    }
    const [cal]=await Promise.all([p.waitForEvent('download'),p.click('#beltExport')]);
    assert.match(require('node:fs').readFileSync(await cal.path(),'utf8').trim(),/dense,6,8,0,regression$/);
    await p.locator('#beltSeek').evaluate(e=>{e.value=2.5;e.dispatchEvent(new Event('input'))});
    await p.waitForFunction(()=>!document.querySelector('#beltVideo').seeking);
    assert.doesNotMatch(await p.innerText('#beltCount'),/После калибровки/);
    await p.check('#beltCluster');
    assert.equal(await p.isChecked('#beltDense'),false);
    assert.ok(await p.locator('#beltOverlay').isEnabled());
    assert.match(await p.innerText('#beltCount'),/^В кадре: [0-9]+$/);
    assert.equal(await actual.inputValue(),'');
    await p.uncheck('#beltCluster');
    assert.equal(await actual.inputValue(),String(count+2));
   }else assert.equal(await p.inputValue('#beltActual'),'');
   const screen=p.locator('#beltScreen');
   console.log(name,time,await p.locator('#beltCount').innerText());
   await screen.screenshot({path:path.join(dir,name+'-preview.png')});
   const before=await screen.evaluate(c=>c.toDataURL());
   await p.uncheck('#beltOverlay');
   if(!/ 0$/.test(await p.locator('#beltCount').innerText()))assert.ok(before!==await screen.evaluate(c=>c.toDataURL()));
   await p.check('#beltOverlay');
  }
  if(examples.some(([name])=>name==='Printed')){
   // Force the stale-zero condition while retaining the real box counter.
   await p.evaluate(()=>{window.denseParcelCount=()=>0});
   await p.check('#beltDense');
   for(const t of [0.5,2,3.5,5,6.5,8,12.5]){
    await p.locator('#beltSeek').evaluate((e,t)=>{e.value=t;e.dispatchEvent(new Event('input'))},t);
    await p.waitForFunction(t=>{const v=document.querySelector('#beltVideo');return !v.seeking&&Math.abs(v.currentTime-t)<.05&&!document.querySelector('#beltActual').disabled},t);
    if(t===12.5)assert.match(await p.innerText('#beltCount'),/Резерв по рамкам: [1-9]/);
    await p.fill('#beltActual','4');await p.click('#beltSave');
   }
   const [file]=await Promise.all([p.waitForEvent('download'),p.click('#beltExport')]);
   assert.match(require('node:fs').readFileSync(await file.path(),'utf8').trim(),/dense,6,[1-9]\d*,-?\d+,boxes$/);
   await p.uncheck('#beltDense');
  }
  await p.selectOption('#beltCamera','contrast');
  assert.ok(await p.locator('#beltReview').isHidden());
  for(const [shade,expected] of [[15,1],[32,1],[90,0]]){
   await p.locator('#beltShade').evaluate((e,v)=>{e.value=v;e.dispatchEvent(new Event('input'))},shade);
   assert.equal(await p.locator('#beltCount').innerText(),'В кадре: '+expected);
  }
  await p.goto(pathToFileURL(path.resolve('warehouse.html')).href);
  await p.locator('#demo details summary').first().click();
  for(const name of ['SLAM.webm','SICK.webm','Fanuc.webm','Extra/SLAM-2.webm','Extra/Fanuc-2.webm','Extra/Heathrow.mp4','Extra/Ramgoolam.webm','Extra/Krispy_Kreme.mp4','Extra/Conveyor.webm','Extra/Docks-1.webm','Extra/Docks-2.webm']){
   await p.setInputFiles('#beltFile',path.join(dir,name));
   await p.waitForFunction(()=>!document.querySelector('#beltPlay').disabled);
   assert.equal(await p.inputValue('#beltCamera'),'');
   await p.click('#beltPlay');
   await p.waitForFunction(()=>document.querySelector('#beltVideo').currentTime>.4);
   assert.ok(await p.locator('#beltActual').isDisabled());
   console.log('Original',name,await p.locator('#beltCount').innerText());
  }
  assert.deepEqual(errors,[]);
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
