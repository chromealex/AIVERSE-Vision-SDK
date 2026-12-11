// Verify imported mask placement on the canvas inside the packaged Studio extension.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {chromium} = require('playwright');

function fixture(folder, sar, rotation) {
  const base = path.join(folder, 'base.mp4');
  const video = path.join(folder, `marker-${sar}-${rotation}.mp4`);
  const ffmpeg = args => execFileSync('ffmpeg', ['-nostdin', '-v', 'error', '-y', ...args]);
  ffmpeg(['-f', 'lavfi', '-i', 'color=black:s=160x96:r=2',
    '-vf', 'drawbox=x=22:y=48:w=48:h=30:color=red:t=fill,setsar='+sar,
    '-frames:v', '2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', base]);
  ffmpeg(['-display_rotation', String(rotation), '-i', base, '-c', 'copy', video]);
  const rgb = ffmpeg(['-i', video, '-map', '0:v:0', '-vf', 'scale=304:304',
    '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']);
  const runs = [];
  let left=304, top=304, right=0, bottom=0;
  for(let y=0;y<304;y++){
    let first=304, last=-1;
    for(let x=0;x<304;x++) if(rgb[3*(304*y+x)]>150){first=Math.min(first,x);last=x}
    if(last<0)continue;
    runs.push(304*y+first,last-first+1);
    left=Math.min(first,left);right=Math.max(last+1,right);top=Math.min(top,y);bottom=y+1;
  }
  assert.ok(right>left && bottom>top);
  const boxes=[[left,top,right-left,bottom-top]];
  const sha256=createHash('sha256').update(fs.readFileSync(video)).digest('hex');
  return {video, analysis:{format:'parcel-304-v1',sha256,us:[0,500000],frames:[boxes,boxes],masks:[[runs],[runs]]}};
}

function measure(ui){
  return ui.locator('#beltScreen').evaluate(canvas=>{
    const ctx=canvas.getContext('2d');
    let shape;
    const fill=ctx.fill;
    ctx.fill=function(...args){
      if(args[1]==='evenodd')shape=args[0];
      return fill.apply(this,args);
    };
    try {document.querySelector('#beltMasks').dispatchEvent(new Event('change'))} finally {ctx.fill=fill}
    if(!shape)throw Error('Missing imported contour');
    const mask=document.createElement('canvas');mask.width=canvas.width;mask.height=canvas.height;
    const ink=mask.getContext('2d');ink.fill(shape,'evenodd');
    const coverage=ink.getImageData(0,0,mask.width,mask.height).data;
    const screen=ctx.getImageData(0,0,canvas.width,canvas.height).data;
    let common=0,union=0;
    for(let i=0;i<screen.length;i+=4){
      const red=screen[i]>150 && screen[i+1]<100 && screen[i+2]<100;
      const owned=coverage[i+3]>=128;
      if(red && owned)common++;
      if(red || owned)union++;
    }
    const v=document.querySelector('#beltVideo');
    return {iou:common/union,aspect:v.videoWidth/v.videoHeight};
  });
}


async function check(ui, folder, sar, rotation) {
  const {video,analysis}=fixture(folder,sar,rotation);
  await ui.locator('#beltFile').setInputFiles(video);
  await ui.locator('#beltPlay:enabled').waitFor();
  await ui.locator('#beltMasks').check();
  await ui.locator('#beltVolume').uncheck();
  await ui.locator('#beltOverlay').uncheck();
  await ui.locator('#beltAnalysis').setInputFiles({name:'mask.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(analysis))});
  await ui.getByText('Загружены маски объектов',{exact:true}).waitFor();
  const first=await measure(ui);
  await ui.locator('#beltVideo').evaluate(v=>{v.currentTime=.5});
  await ui.locator('#beltVideo').evaluate(v=>{
    if(v.seeking)return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(Error('Video seek timed out')),5000);
      v.addEventListener('seeked',()=>{clearTimeout(timer);resolve()},{once:true});
    });
  });
  const second=await measure(ui);
  const expected=160/96*sar;
  for(const metrics of [first,second]){
    assert.ok(Math.abs(metrics.aspect-(rotation%180===0?expected:1/expected))<.02,JSON.stringify(metrics));
    assert.ok(metrics.iou>.90,JSON.stringify({sar,rotation,...metrics}));
  }
  console.log({sar,rotation,first:first.iou,second:second.iou});
}

(async()=>{
  const folder=fs.mkdtempSync(path.join(os.tmpdir(),'vision-mask-geometry-'));
  const browser=await chromium.launch({channel:'chrome'});
  try{
    const panel=execFileSync('unzip',['-p',process.argv[2],'vision-sdk/panel.html'],{encoding:'utf8'});
    const page=await browser.newPage();
    await page.route('http://localhost/',r=>r.fulfill({contentType:'text/html',body:'<iframe sandbox="allow-scripts allow-downloads" style="width:1200px;height:800px"></iframe>'}));
    await page.goto('http://localhost/');
    await page.locator('iframe').evaluate((frame,html)=>{frame.srcdoc=html},panel);
    const shell=page.frameLocator('iframe');
    await shell.locator('#overview .links button').filter({hasText:'Посылки'}).click();
    const ui=shell.frameLocator('[title=warehouse]');
    for(const [sar,rotation] of [[1,0],[2,0],[2,90],[1,180],[1,270]])await check(ui,folder,sar,rotation);
  }finally{await browser.close();fs.rmSync(folder,{recursive:true,force:true})}
})().catch(err=>{console.error(err);process.exitCode=1});
