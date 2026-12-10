const {chromium}=require('playwright'),assert=require('node:assert/strict');
const path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const dir=path.resolve(process.argv[2]);
 const b=await chromium.launch({channel:'chrome'});
 try{
  const p=await b.newPage({viewport:{width:1080,height:950}});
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
   const screen=p.locator('#beltScreen');
   console.log(name,time,await p.locator('#beltCount').innerText());
   await screen.screenshot({path:path.join(dir,name+'-preview.png')});
   const before=await screen.evaluate(c=>c.toDataURL());
   await p.uncheck('#beltOverlay');
   if(!/ 0$/.test(await p.locator('#beltCount').innerText()))assert.ok(before!==await screen.evaluate(c=>c.toDataURL()));
   await p.check('#beltOverlay');
  }
  await p.selectOption('#beltCamera','contrast');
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
   console.log('Original',name,await p.locator('#beltCount').innerText());
  }
  assert.deepEqual(errors,[]);
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
