const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
  const p=await browser.newPage({viewport:{width:1450,height:940}});
  const errors=[];p.setDefaultTimeout(7500);p.on('pageerror',e=>errors.push(String(e)));
  await p.goto(pathToFileURL(path.resolve(process.env.PANEL||'multi-camera.html')).href);
  await p.waitForFunction(()=>document.querySelector('#shared').textContent==='3');
  await p.click('#play');
  assert.equal(await p.textContent('#total'),'3');
  if(process.env.PREVIEW)await p.screenshot({path:process.env.PREVIEW});
  await p.locator('#time').evaluate(el=>{el.value=4.5;el.dispatchEvent(new Event('input'))});
  assert.equal(await p.textContent('#shared'),'2');
  await p.click('#play');
  await p.waitForFunction(()=>document.querySelector('#shared').textContent==='3');
  assert.equal(await p.textContent('#total'),'3');
  if(process.argv[2]&&process.argv[3]){
   await p.setInputFiles('#a',process.argv[2]);await p.setInputFiles('#b',process.argv[3]);
   await p.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Камера А'));
   const cv=p.locator('canvas');
   for(let i=0;i<2;i++){
    const r=await cv.nth(i).boundingBox();
    for(const [x,y] of [[.01,.01],[.99,.01],[.99,.99],[.01,.99]])
     await p.mouse.click(r.x+(i?1-x:x)*r.width,r.y+y*r.height);
   }
   await p.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Распознавание'));
   await p.click('#play');await p.waitForTimeout(1100);await p.click('#play');
   console.log('Detector observations',await p.textContent('#visible'),await p.textContent('#shared'),await p.textContent('#total'));
   await p.click('#restart');
   const cameras=[0,1].map(i=>Array.from({length:100},(_,j)=>({ms:40*j,objects:[
    {localId:i?84:5,category:'Погрузчик',box:[i?.7:.2,.2,.1,.3]},
    {localId:i?17:8,category:'Покупатель',box:[i?.3:.6,.4,.1,.4]}]})));
   await p.setInputFiles('#file',{name:'example.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({cameras}))});
   await p.waitForFunction(()=>document.querySelector('#shared').textContent==='2'&&document.querySelector('#legend').textContent.includes('Погрузчик'));
   await p.click('#play');await p.waitForTimeout(650);await p.click('#play');
   assert.equal(await p.textContent('#total'),'2');
   assert.equal(await p.textContent('#shared'),'2');
   assert.match(await p.textContent('#legend'),/№01.*Погрузчик.*№02.*Покупатель/);
   await p.setInputFiles('#file',{name:'bad.json',mimeType:'application/json',buffer:Buffer.from('{}')});
   await p.waitForFunction(()=>document.querySelector('#status').classList.contains('error'));
  }
  assert.deepEqual(errors,[]);console.log('PASS');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
