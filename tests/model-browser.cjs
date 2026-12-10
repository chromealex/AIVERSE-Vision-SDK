const {chromium}=require('playwright');
const {readFileSync}=require('node:fs');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']});
 try{
  const p=await b.newPage({viewport:{width:1024,height:820}});
  const errors=[];p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(45000);
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
  await p.goto(pathToFileURL(path.resolve('Warehouse-3D.html')).href);
  await p.locator('#showroom canvas').waitFor();
  await p.click('#closeTour');
  await p.locator('#demo').waitFor();
  await p.goto('about:blank');
  await p.setContent('<iframe style="width:960px;height:760px" sandbox="allow-scripts allow-downloads allow-popups allow-popups-to-escape-sandbox"></iframe>');
  await p.locator('iframe').evaluate((f,html)=>{f.srcdoc=html},readFileSync(process.argv[2]||'warehouse.html','utf8'));
  const f=p.frameLocator('iframe');
  await f.locator('#sampleCounts').click();
  await f.locator('#tour3').click();
  await f.locator('#showroom canvas').waitFor();
  const views=new Set();
  for(const id of ['home3','down3','pack3','interior3','floor3','close3']){
   await f.locator('#'+id).click();
   await f.locator('canvas').first().evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))));
   const size=await f.locator('#showroom canvas').evaluate(c=>c.toDataURL().length);
   assert.ok(size>20000);views.add(size);
  }
  assert.equal(views.size,6);
  const capture=()=>f.locator('#showroom canvas').evaluate(async c=>{
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())));
    return c.toDataURL().length;
  });
  const base=await capture();
  for(const name of ['ao3','mirror3','bounce3','lights3']){
    const control=f.locator('#'+name);
    assert.ok(await control.isChecked());
    await control.uncheck();
    const off=await capture();
    assert.notEqual(off,base,name+' must change the rendered view');
    await control.check();
    assert.equal(await capture(),base,name+' must restore the rendered view');
  }
  await f.locator('#floor3').click();
  const floorSample=()=>f.locator('#showroom canvas').evaluate(async c=>{
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    const gl=c.getContext('webgl2');
    const data=new Uint8Array(256*128*4);
    gl.readPixels(Math.floor(c.width*.45),32,256,128,gl.RGBA,gl.UNSIGNED_BYTE,data);
    if(!data.some((v,i)=>i%4===0&&v>10))throw Error('Empty floor sample');
    return btoa(Array.from(data,v=>String.fromCharCode(v)).join(''));
  });
  const lit=await floorSample();
  await f.locator('#roof3').uncheck();
  assert.ok(lit===await floorSample(),'Roof visibility changed floor lighting');
  console.log('Roof cutaway preserved all 32768 sampled floor pixels');
  await f.locator('#home3').click();
  const open=await capture();
  await f.locator('#shutters3').check();
  assert.notEqual(await capture(),open);
  await f.locator('#shutters3').uncheck();
  assert.equal(await capture(),open);
  await f.locator('#sun3').evaluate(n=>{n.value=23;n.dispatchEvent(new Event('input'))});
  assert.notEqual(await capture(),open);
  console.log('Solar bearing and closing the glazed openings changed the rendered view');
  console.log('SAO and planar reflections independently changed and restored the aisle view');
  await f.locator('#closeTour').click();
  await f.locator('#demo').waitFor();
  assert.deepEqual(errors,[]);
  console.log('Standalone and sandbox WebGL: all views and return to dashboard passed');
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
