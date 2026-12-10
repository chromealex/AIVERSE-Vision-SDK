const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
;(async()=>{
 const b=await chromium.launch({channel:'chrome'})
 try{
  const page=await b.newPage({viewport:{width:1250,height:960}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.setDefaultTimeout(12000)
  await page.route("https://studio.test/",r=>r.fulfill({contentType:"text/html",body:"<main></main>"}))
  await page.goto("https://studio.test/")
  const html=fs.readFileSync(process.env.PANEL||'warehouse.html','utf8')
  assert(Buffer.byteLength(html)<=1048576)
  async function open(){
   await page.setContent('<iframe style="width:1200px;height:930px" sandbox="allow-scripts allow-downloads"></iframe>')
   await page.locator('iframe').evaluate((f,s)=>f.srcdoc=s,html)
   const f=page.frameLocator('iframe')
   await f.locator('#ds > summary').waitFor({state:'attached'})
   if(await f.locator('#closeTour').isVisible())await f.locator('#closeTour').click()
   await f.locator('#ds > summary').click()
   return id=>f.locator('#ds'+id)
  }
  let q=await open()
  const file=async (id,name,buffer)=>q(id).setInputFiles({name,mimeType:'application/json',buffer})
  const save=async()=>{
   const [download]=await Promise.all([page.waitForEvent('download'),q('Save').click()])
   return fs.readFileSync(await download.path())
  }
  if(process.argv[2]){
   const input=fs.readFileSync(process.argv[2]), expected=JSON.parse(input)
   await file('Open','starter.json',input)
   await q('List button').last().waitFor({state:'attached'})
   assert.equal(await q('List button').count(),expected.photos.length)
   const output=await save()
   assert.deepEqual(JSON.parse(output),expected)
   if(process.argv[3]){
    fs.writeFileSync(process.argv[3],output)
    await q('List button').filter({hasText:'SLAM-01.jpg'}).click()
    await q('Canvas').evaluate(c=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(c.width)))))
    await page.screenshot({path:path.join(path.dirname(process.argv[3]),'dataset.png')})
   }
   q=await open()
  }
  const images=await page.evaluate(()=>[1,2].map(n=>{
   const c=document.createElement('canvas');c.width=360;c.height=240
   const x=c.getContext('2d');x.fillStyle=n===1?'red':'blue';x.fillRect(0,0,200,125)
   return c.toDataURL().split(',')[1]
  }))
  const files=images.map((s,i)=>({name:i+'.png',mimeType:'image/png',buffer:Buffer.from(s,'base64')}))
  await q('Photos').setInputFiles([...files,files[0]])
  await q('Canvas').waitFor()
  const queue=async(total,blank,marked,locked=false)=>{
   for(const [id,n] of Object.entries({Pending:total,Blank:blank,Marked:marked})){
    assert.equal((await q(id).textContent()).split(' · ').pop(),String(n))
    assert.equal(await q(id).isDisabled(),locked||!n)
   }
  }
  await queue(2,2,0)
  await q('Category').fill('Контейнер')
  await q('Add').click()
  assert.equal(await q('Mode').inputValue(),'user/Контейнер')
  await q('Category').fill(' контейнер ');await q('Add').click()
  assert.equal(await q('Mode option[value="user/Контейнер"]').count(),1)
  await q('Split').selectOption('val')
  for(const [x,y] of [[12,15],[150,15],[150,150],[12,150]])await q('Canvas').click({position:{x,y}})
  assert(await q('Next').isDisabled())
  await queue(2,2,0,true)
  await q('Done').click()
  await queue(2,1,1)
  await q('Blank').click()
  assert.match(await q('Hint').textContent(),/^1\.png/)
  await q('Marked').click()
  assert.match(await q('Hint').textContent(),/^0\.png/)
  await q('Empty').click()
  await queue(1,1,0)
  await q('Pending').click()
  await q('Empty').click()
  await queue(0,0,0)
  await q('Empty').click()
  await queue(1,1,0)
  assert.equal(await q('Split').inputValue(),'val')
  await q('Remove').click();await q('Restore').click()
  const raw=await save(),doc=JSON.parse(raw)
  assert.equal(doc.photos.length,2);assert.equal(doc.photos[0].objects[0].points.length,4)
  assert.deepEqual(doc.photos.map(p=>p.reviewed),[true,false])
  q=await open()
  doc.photos[1].split='test'
  await file('Open','bad.json',Buffer.from(JSON.stringify(doc)))
  await q('Status').filter({hasText:'Не удалось'}).waitFor()
  assert.equal(await q('List button').count(),0)
  await file('Open','good.json',raw)
  await q('Canvas').waitFor()
  await queue(1,1,0)
  assert.deepEqual(JSON.parse(await save()),JSON.parse(raw))
  await q('Undo').click()
  assert(await q('Save').isDisabled())
  q=await open()
  await q('Canvas').evaluate(c=>{
   const ctx=c.getContext('2d'), draw=ctx.fillText.bind(ctx)
   c.labels=[]
   ctx.fillText=(text,...args)=>{c.labels.push(String(text));draw(text,...args)}
  })
  const dense=JSON.parse(raw)
  dense.photos[0].objects=Array.from({length:6},(_,i)=>{
   const x=.05+.30*(i%3),y=.05+.45*Math.floor(i/3)
   return {kind:'parcel',points:[[x,y],[x+.2,y],[x+.2,y+.3],[x,y+.3]]}
  })
  await file('Open','dense.json',Buffer.from(JSON.stringify(dense)))
  await q('Canvas').waitFor()
  await q('Canvas').evaluate(c=>new Promise(resolve=>requestAnimationFrame(()=>resolve())))
  assert.deepEqual(await q('Canvas').evaluate(c=>c.labels.slice(-6)),['1','2','3','4','5','6'])
  assert.deepEqual(JSON.parse(await save()),dense)
  assert.deepEqual(errors,[])
  console.log('Dataset import, classes, annotations, split, undo and round trip passed')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
