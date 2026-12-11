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
  let panel=page;
  const target=path.resolve(process.argv[3]||'warehouse.html');
  if (target.endsWith('.zip')) {
    const html=require('node:child_process').execFileSync('unzip',['-p',target,'vision-sdk/panel.html'],{encoding:'utf8'});
    await page.route('http://localhost/',route=>route.fulfill({contentType:'text/html',body:'<!doctype html>'}));
    await page.goto('http://localhost/');
    await page.setContent('<iframe style="width:1000px;height:800px" sandbox="allow-scripts allow-downloads"></iframe>');
    await page.locator('iframe').evaluate((frame,source)=>{frame.srcdoc=source},html);
    const shell=page.frameLocator('iframe');
    await shell.locator('#overview .links button').filter({hasText:'Посылки'}).click();
    panel=await (await shell.locator('[title=warehouse]').elementHandle()).contentFrame();
  } else {
    await page.goto(pathToFileURL(target).href);
    if(await page.locator('#physical').isVisible())await page.evaluate(()=>document.querySelector('#closeTour').click());
    const tab=page.locator('#demo details summary').first();
    if(await tab.count())await tab.click();
  }
  const file=panel.locator('#beltFile'),analysis=panel.locator('#beltAnalysis');
  await file.setInputFiles(video);
  await panel.waitForFunction(()=>document.querySelector('#beltVideo').readyState>=2);
  const mismatch={name:'wrong.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...data,sha256:'bad'}))};
  await analysis.setInputFiles(mismatch);
  await panel.waitForFunction(()=>document.querySelector('#beltMessage').textContent.includes('Проверьте файл'));
  assert.ok(await panel.locator('#beltUse').isHidden());
  await analysis.setInputFiles(json);
  await panel.waitForFunction(()=>document.querySelector('#beltOffline').checked);
  const group=data.frames.findIndex((r,i)=>i>0&&r.length>=2);
  assert.ok(group>0,'Expected at least one group of parcels');
  const empty=data.frames.findIndex((r,i)=>i>0&&!r.length);
  const different=data.frames.findIndex((r,i)=>i>0&&r.length!==data.frames[group].length);
  async function checkFrame(i,count){
   const t=(data.us[i]+1000)/1e6;
   await panel.evaluate(t=>{document.querySelector('#beltVideo').currentTime=t},t);
   await panel.waitForFunction(()=>!document.querySelector('#beltVideo').seeking);
   assert.equal(await panel.innerText('#beltCount'),'В кадре: '+count);
  }
  for(const i of [group,empty>0?empty:different,group]){
   assert.ok(i>0,'Expected a second parcel count for seeking');
   await checkFrame(i,data.frames[i].length);
  }
  if(process.argv.includes('--check-mask-pixels')){
   assert.ok(data.masks,'Expected a mask-bearing analysis');
   const maskToggle=panel.locator('#beltMasks');
   const original=await maskToggle.isChecked();
   const labels=panel.locator('#beltOverlay'),volume=panel.locator('#beltVolume');
   const hadLabels=await labels.isChecked(),hadVolume=await volume.isChecked();
   await labels.uncheck();await volume.uncheck();
   // Sample well inside wide horizontal mask runs on two different video frames.
   const examples=[];
   for(let i=1;i<data.masks.length;i++){
    let best=null;
    for(const runs of data.masks[i])for(let k=0;k<runs.length;k+=2){
     const n=runs[k+1],start=runs[k];
     if(n>=8&&(!best||n>best.n))best={n,x:start%304+Math.floor(n/2),y:Math.floor(start/304)};
    }
    if(best)examples.push({i,...best});
   }
   assert.ok(examples.length>=2,'Expected two frames with visible mask interiors');
   for(const sample of [examples[0],examples.at(-1),examples[0]]){
    await checkFrame(sample.i,data.frames[sample.i].length);
    const pixel=()=>panel.evaluate(({x,y})=>{
     const c=document.querySelector('#beltScreen'),v=document.querySelector('#beltVideo');
     const w=Math.min(c.width,c.height*v.videoWidth/v.videoHeight),h=w*v.videoHeight/v.videoWidth;
     return Array.from(c.getContext('2d').getImageData((c.width-w)/2+(x+.5)*w/304,
       (c.height-h)/2+(y+.5)*h/304,1,1).data);
    },sample);
    await maskToggle.uncheck();
    const bare=await pixel();
    await maskToggle.check();
    assert.notDeepEqual(await pixel(),bare,'Mask toggle must repaint the selected parcel');
   }
   await maskToggle.setChecked(original);await labels.setChecked(hadLabels);await volume.setChecked(hadVolume);
  }
  // Some sorting clips are continuously occupied. Exercise zero separately
  // without changing the saved analysis or claiming an observed empty frame.
  if(empty<0){
   const frames=data.frames.slice();
   frames[different]=[];
   await panel.uncheck('#beltOffline');
   await analysis.setInputFiles({name:'empty-fixture.json',mimeType:'application/json',
    buffer:Buffer.from(JSON.stringify({...data,frames,...(data.masks && {masks:data.masks.map((runs,i)=>i===different?[]:runs)})}))});
   await panel.waitForFunction(()=>document.querySelector('#beltOffline').checked);
   await checkFrame(different,0);
   await panel.uncheck('#beltOffline');
   await analysis.setInputFiles(json);
   await panel.waitForFunction(()=>document.querySelector('#beltOffline').checked);
   await checkFrame(group,data.frames[group].length);
  }
  await panel.check('#beltCluster');
  assert.equal(await panel.isChecked('#beltOffline'),false);
  await panel.check('#beltOffline');
  assert.equal(await panel.isChecked('#beltCluster'),false);
  await panel.fill('#beltActual','2');await panel.click('#beltSave');
  const [download]=await Promise.all([page.waitForEvent('download'),panel.click('#beltExport')]);
  assert.ok(fs.readFileSync(await download.path(),'utf8').includes(data.masks?',instance-masks,':',dino,'));
  // Feed only the first and last display callbacks of a known crossing.
  await panel.evaluate(()=>{document.querySelector('#beltVideo').currentTime=0});
  await panel.waitForFunction(()=>!document.querySelector('#beltVideo').seeking);
  await panel.uncheck('#beltOffline');
  const sparse={format:data.format,sha256:data.sha256,us:[0,100000,200000,300000,400000,500000,600000],
    frames:[80,100,120,140,160,180,200].map(x=>[[x,12,40,28]])};
  await analysis.setInputFiles({name:'sparse.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(sparse))});
  await panel.waitForFunction(()=>document.querySelector('#beltOffline').checked&&document.querySelector('#beltNumbers').textContent.includes('№1')&&document.querySelector('#beltCount').textContent==='В кадре: 1');
  const playCrossing=()=>panel.evaluate(async()=>{
    const v=document.querySelector('#beltVideo');
    const original=v.requestVideoFrameCallback;
    let callback;
    v.requestVideoFrameCallback=fn=>{callback=fn;return 0};
    await v.play();
    callback(0,{mediaTime:.6});
    callback(0,{mediaTime:.6});
    v.pause();
    v.requestVideoFrameCallback=original;
    return [document.querySelector('#beltPasses').textContent,document.querySelector('#beltNumbers').textContent];
  });
  const crossed=['Прошло: 1','Видимые номера №1 ✓'];
  assert.deepEqual(await playCrossing(),crossed);
  await panel.evaluate(()=>{document.querySelector('#beltVideo').currentTime=.6});
  await panel.waitForFunction(()=>!document.querySelector('#beltVideo').seeking);
  assert.equal(await panel.innerText('#beltPasses'),'Прошло: 0');
  await panel.evaluate(()=>{document.querySelector('#beltVideo').currentTime=0});
  await panel.waitForFunction(()=>!document.querySelector('#beltVideo').seeking &&
    document.querySelector('#beltNumbers').textContent==='Видимые номера №1');
  assert.deepEqual(await playCrossing(),crossed);
  await file.setInputFiles(process.argv[4]||path.join(path.dirname(video),'SICK.webm'));
  assert.equal(await panel.isChecked('#beltOffline'),false);
  assert.ok(await panel.locator('#beltUse').isHidden());
  assert.deepEqual(errors,[]);
  console.log('Verified hash rejection, valid import, seek, empty frames, CSV, skipped callbacks, counter and source reset');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
