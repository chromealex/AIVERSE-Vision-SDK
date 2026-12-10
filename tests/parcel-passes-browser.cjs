// Real-time smoke test. Callback cadence and resampling vary by browser and device.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto');
const assert=require('node:assert/strict');
const ref=require('./belts/parcel-passes.json')['cartons.mp4'];
const clip=path.resolve(process.argv[2]),rate=Number(process.argv[3]||1);
assert.ok([.25,.5,1].includes(rate));
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(clip)).digest('hex'),ref.sha256);
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',err=>errors.push(err.message));
  await page.goto(pathToFileURL(path.resolve(__dirname,'../warehouse.html')).href);
  await page.locator('#demo details summary').first().click();
  await page.locator('#beltFile').setInputFiles(clip);
  await page.waitForFunction(()=>document.querySelector('#beltVideo').readyState>=2);
  const result=await page.evaluate(async rate=>{
   const v=document.querySelector('#beltVideo'),p=document.querySelector('#beltPasses');
   const events=[];
   let last=p.textContent,updates=0;
   const observer=new MutationObserver(()=>{
    updates++;
    if(last===p.textContent)return;
    last=p.textContent;
    events.push({time:v.currentTime,total:last,labels:document.querySelector('#beltNumbers').textContent});
   });
   observer.observe(p,{childList:true});
   v.playbackRate=rate;
   const ended=new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(Error('Playback timed out')),90000);
    v.onended=()=>{clearTimeout(timer);resolve()};
   });
   await v.play();await ended;
   observer.disconnect();
   return {rate,updates,events,total:p.textContent};
  },rate);
  console.log(JSON.stringify(result));
  assert.deepEqual(errors,[]);
  assert.equal(result.events.length,ref.windows.length);
  for(const [i,[start,end]] of ref.windows.entries()){
   const event=result.events[i];
   assert.equal(event.total,'Прошло: '+(i+1));
   // 50 fps source. UI time includes decoding and presentation delay.
   assert.ok(event.time>=start/50&&event.time<=(end+1)/50,'Unexpected display time '+event.time);
  }
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
