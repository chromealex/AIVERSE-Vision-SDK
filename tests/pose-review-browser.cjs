// Exercise the actual project ZIP in the same nested sandbox as Plugin Manager.
const {chromium}=require('playwright');
const {execFileSync}=require('node:child_process');
const path=require('node:path');
const assert=require('node:assert/strict');
const zip=path.resolve(process.argv[2]||'packages/Vision-SDK-0.7.41.zip');
const html=execFileSync('python3',['-c',[
  'import sys,zipfile',
  'z=zipfile.ZipFile(sys.argv[1])',
  'member="vision-sdk/panel.html"',
  'assert "vision-sdk/panel.json" in z.namelist() and z.getinfo(member).file_size<=1048576',
  'sys.stdout.buffer.write(z.read(member))'
].join('\n'),zip],{encoding:'utf8'});
(async()=>{
 const browser=await chromium.launch(process.env.CHROMIUM_EXECUTABLE_PATH ? {executablePath:process.env.CHROMIUM_EXECUTABLE_PATH} : {channel:'chrome'});
 try{
  const page=await browser.newPage({viewport:{width:1250,height:820}});
  const errors=[];
  page.setDefaultTimeout(12000);
  page.on('pageerror',err=>errors.push(err.message));
  await page.route('http://localhost/',route=>route.fulfill({contentType:'text/html',body:'<!doctype html>'}));
  await page.goto('http://localhost/');
  await page.setContent('<iframe style="width:940px;height:570px" sandbox="allow-scripts allow-downloads"></iframe>');
  await page.evaluate(html=>{document.querySelector('iframe').srcdoc=html},html);
  const frame=page.frameLocator('iframe'),cam=frame.frameLocator('[title=cameras]'),wh=frame.frameLocator('[title=warehouse]');
  const dir=process.argv[3], fs=require('node:fs');
  const clips=['dock-2','dock-1','shop','new','empty'].map(k=>path.resolve(dir,k+'.pose.json'));
  await frame.locator('nav #poses').click();
  const panel=frame.frameLocator('[title=poses]'), get=id=>panel.locator('#'+id);
  await get('files').setInputFiles(clips);
  let frames=0, labels=0;
  for(const [j,file] of clips.entries()){
   const data=JSON.parse(fs.readFileSync(file));
   if(j)await get('clips').selectOption(String(j));
   await get('desk').waitFor();
   const v=panel.locator('video');
   assert.equal(await panel.locator('#bars i').count(),data.frames.length);
   for(const [i,row] of data.frames.entries()){
    if(i)await get('next').evaluate(b=>b.click());
    await v.evaluate(async v=>{if(v.seeking)await new Promise(r=>v.addEventListener('seeked',r,{once:true}))});
    assert.equal(await v.evaluate(v=>Math.floor(v.currentTime*12)),i);
    assert.equal(await get('frame').innerText(),'Кадр '+(i+1)+' / '+data.frames.length);
    assert.equal(await get('count').innerText(),'Поз в кадре · '+row[0]);
    assert.ok((await get('score').innerText()).startsWith(row.length===3?'Совпало '+row[1]+' из '+row[2]:'Без ручной разметки'));
    if(row.length===3)labels++;
    frames++;
   }
   const marks=panel.locator('#jump button');
   assert.equal(await marks.count(),data.frames.filter(r=>r.length===3).length);
   if(await marks.count()){
    await marks.first().click();
    assert.equal(Number(await get('seek').inputValue()),data.frames.findIndex(r=>r.length===3));
   }
   if(!j){
    if(process.argv[4])await page.locator('iframe').screenshot({path:process.argv[4]});
    await get('rate').selectOption({index:0});
    await get('play').click();
    await page.waitForTimeout(300);
    assert.equal(await v.evaluate(v=>v.paused),false);
    await frame.locator('nav #models').click();
    await frame.locator('nav #poses').click();
    assert.equal(await v.evaluate(v=>v.paused),true);
    assert.equal(await v.evaluate(v=>Math.floor(v.currentTime*12)),Number(await get('seek').inputValue()));
   }
  }
  await page.locator('iframe').evaluate(f=>f.style.width='390px');
  assert.ok(await panel.locator('body').evaluate(b=>b.scrollWidth<=innerWidth));
  const original=JSON.parse(fs.readFileSync(clips[0]));
  for(const change of [{sha256:'bad'},{frames:[[-1]]},{frames:[[0,1,1]]},{frames:[[0]]},{width:1}]){
   await get('files').setInputFiles({name:'invalid.pose.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({...original,...change}))});
   await get('error').waitFor();
   assert.equal(await panel.locator('video').count(),0);
  }
  await get('files').setInputFiles(clips[0]);await get('desk').waitFor();
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({clips:clips.length,frames,labels,invalidFilesRejected:5}));
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
