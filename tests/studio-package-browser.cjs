// Exercise the actual project ZIP in the same nested sandbox as Plugin Manager.
const {chromium}=require('playwright');
const {execFileSync}=require('node:child_process');
const path=require('node:path');
const assert=require('node:assert/strict');
const zip=path.resolve(process.argv[2]||'packages/Vision-SDK-0.7.39.zip');
const html=execFileSync('python3',['-c',[
  'import sys,zipfile',
  'z=zipfile.ZipFile(sys.argv[1])',
  'member="vision-sdk/panel.html"',
  'assert "vision-sdk/panel.json" in z.namelist() and z.getinfo(member).file_size<=1048576',
  'sys.stdout.buffer.write(z.read(member))'
].join('\n'),zip],{encoding:'utf8'});
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
  const page=await browser.newPage({viewport:{width:1250,height:820}});
  const errors=[];
  const backend=process.env.PARCEL_BACKEND;
  if(backend)await page.addInitScript(mode=>{
    window.parcelRuntime=[];
    WebAssembly.Instance=new Proxy(WebAssembly.Instance,{
      construct(target,args){
        const instance=Reflect.construct(target,args);
        if(instance.exports.dot)window.parcelRuntime.push('simd');
        return instance;
      }
    });
    if(mode==='blocked')WebAssembly.Module=class {
      constructor(){window.parcelRuntime.push('blocked');throw new Error('restricted')}
    };
  },backend);
  page.setDefaultTimeout(180000);
  page.on('pageerror',err=>errors.push(err.message));
  await page.route('http://localhost/',route=>route.fulfill({contentType:'text/html',body:'<!doctype html>'}));
  await page.goto('http://localhost/');
  await page.setContent('<iframe style="width:940px;height:570px" sandbox="allow-scripts allow-downloads"></iframe>');
  await page.evaluate(html=>{document.querySelector('iframe').srcdoc=html},html);
  const frame=page.frameLocator('iframe'),cam=frame.frameLocator('[title=cameras]'),wh=frame.frameLocator('[title=warehouse]');
  const overview=frame.locator('#overview');
  await overview.waitFor();
  // Studio has not sent a locale yet: English is the default everywhere.
  const cyrillic=/[А-Яа-яЁё]/;
  const english=async(name,body)=>{
   const text=await body.innerText();
   assert.ok(!cyrillic.test(text),name+' shows Russian: '+(text.match(/[^\n]*[А-Яа-яЁё][^\n]*/g)||[]).join(' / '));
  };
  await frame.locator('nav #cameras',{hasText:'Camera matching'}).waitFor();
  await english('overview',frame.locator('body'));
  // Studio pushes its language; the shell forwards it to every page. The checks below read the Russian labels.
  const studioLocale=locale=>page.evaluate(locale=>document.querySelector('iframe').contentWindow.postMessage({type:'aiverse:locale',locale},'*'),locale);
  await studioLocale('ru');
  await frame.locator('nav #cameras',{hasText:'Сведение камер'}).waitFor();
  assert.equal(await frame.locator('nav #home').getAttribute('aria-pressed'),'true');
  assert.equal(await frame.locator('main iframe').count(),0);
  const pictures=overview.locator('figure img');
  assert.equal(await pictures.count(),2);
  assert.ok(await pictures.evaluateAll(async images=>{
    await Promise.all(images.map(image=>image.decode()));
    return images.every(image=>image.naturalWidth>0 && image.naturalHeight>0 && image.alt.trim());
  }));
  const sections=['Модели','Видео и метрики','Сведение камер','Датасеты','Посылки',
    'Позы людей','Загрузка проходов','План склада','Склад в 3D'];
  const links=overview.locator('.links button');
  assert.deepEqual(await links.evaluateAll(buttons=>buttons.map(b=>b.firstChild.textContent)),sections);
  if(process.env.OVERVIEW_PREVIEW){
    const plugin=page.locator('body > iframe');
    await plugin.evaluate(el=>{el.style.width='1200px';el.style.height='790px'});
    await plugin.screenshot({path:process.env.OVERVIEW_PREVIEW});
  }
  await links.filter({hasText:'Сведение камер'}).click();
  assert.equal(await overview.isVisible(),false);
  await cam.locator('#play').waitFor();
  await studioLocale('en');
  await cam.locator('#play',{hasText:/^(Play|Pause)$/}).waitFor();
  await english('cameras',cam.locator('body'));
  await studioLocale('ru');
  await cam.locator('#play',{hasText:/^(Пуск|Пауза)$/}).waitFor();
  console.log('locale follows Studio: en by default, ru, en and back');
  await require('./multi-camera-browser.cjs').exerciseCameras(cam, process.argv.slice(3));
  if(await cam.locator('#play').textContent()==='Пауза')await cam.locator('#play').click();
  await frame.locator('nav #home').click();
  await overview.waitFor();
  assert.equal(await frame.locator('[title=cameras]').isVisible(),false);
  console.log('Overview verified: two images, nine sections, navigation to cameras and back');
  if(process.env.CAMERA_ONLY){assert.deepEqual(errors,[]);return}
  assert.equal(await frame.locator('nav details').evaluate(el=>el.open),false);
  await frame.locator('nav #models').click();
  const models=frame.frameLocator('[title=models]');
  await models.getByText('YOLO11s',{exact:true}).waitFor();
  await models.getByText('carton-patch-weights.js',{exact:true}).waitFor();
  assert.equal(await models.locator('article').count(),8);
  console.log('model inventory visible');
  await frame.locator('nav #media').click();
  const media=frame.frameLocator('[title=media]');
  await media.locator('#players video').first().waitFor();
  if(process.argv[3]){
   for(const input of await media.locator('input[type=file]').all())await input.setInputFiles(path.resolve(process.argv[3]));
   await media.locator('#play:enabled').click();
   await media.locator('#pause').click();
   assert.equal(await media.locator('#players video').count(),2);
   console.log('two local videos loaded and played');
  }
  await frame.locator('nav summary').click();
  let revisiting=false;
  for(const [name,id] of [['parcels','#parcelLab'],['datasets','#dsCategory'],['forecast','#lanes'],
      ['layout','#floor'],['warehouse','#showroom canvas'],['parcels','#parcelLab'],['cameras','#play']]){
   await frame.locator('nav #'+name).click();
   if(name==='warehouse') await wh.locator('#showroom').waitFor();
   await (name==='cameras'?cam:wh).locator(id).waitFor();
   if(name==='parcels'&&process.argv[3]){
    await wh.locator('#beltFile').setInputFiles(path.resolve(process.argv[3]));
    await wh.locator('#beltPlay:enabled').waitFor();
    await wh.locator('#beltSingle').check();
    await wh.locator('#beltEstimate').filter({hasText:'Один проход'}).waitFor();
    assert.match(await wh.locator('#beltCount').innerText(),/В кадре: [0-9]+/);
    const quality=wh.locator('#beltQuality');
    assert.ok(await quality.isChecked());
    await wh.locator('#beltActual').fill('3');
    await wh.locator('#beltSave').click();
    await quality.uncheck();
    assert.equal(await wh.locator('#beltActual').inputValue(),'');
    await quality.check();
    assert.equal(await wh.locator('#beltActual').inputValue(),'3');
    const multi=wh.locator('#beltMultiSize');
    await multi.check();
    await wh.locator('#beltEstimate').filter({hasText:'Три масштаба'}).waitFor();
    assert.equal(await quality.isVisible(),false);
    assert.equal(await wh.locator('#beltSingle').isChecked(),false);
    assert.equal(await wh.locator('#beltActual').inputValue(),revisiting?'4':'');
    revisiting=true;
    await wh.locator('#beltActual').fill('4');
    await wh.locator('#beltSave').click();
    await wh.locator('#beltSingle').check();
    assert.equal(await multi.isChecked(),false);
    assert.equal(await wh.locator('#beltActual').inputValue(),'3');
    await multi.check();
    assert.equal(await wh.locator('#beltActual').inputValue(),'4');
    await wh.locator('#beltCluster').check();
    assert.equal(await multi.isChecked(),false);
    if(backend){
      const seen=await wh.locator('#beltEstimate').evaluate(()=>window.parcelRuntime);
      assert.ok(seen.includes(backend),JSON.stringify(seen));
      console.log('parcel runtime verified',backend);
    }
    console.log('multi-size detector and separate reviews verified');
    assert.equal(await quality.isVisible(),false);
    assert.equal(await wh.locator('#beltSingle').isChecked(),false);
    await wh.locator('#beltCluster').uncheck();
    console.log('single-pass model and mode switch verified');
   }
   console.log(name,'visible');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
