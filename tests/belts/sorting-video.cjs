// Export a silent 4:3 sorting clip at its constant input frame rate.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {spawn,execFileSync}=require('node:child_process'),{once}=require('node:events');
const {chromium}=require('playwright'),assert=require('node:assert/strict');
async function render(input,output,rate="30",mode){
 const fps=Number(rate);
 assert.ok(Number.isInteger(fps)&&fps>0&&fps<=120,"Expected an integer frame rate from 1 to 120");
 const clip=fs.readFileSync(input);
 assert.ok(mode===undefined||['--single','--multi-size'].includes(mode),'Use --single or --multi-size for in-browser detection');
 const single=mode!==undefined,multi=mode==='--multi-size';
 let side;
 if(single){
  const metadata=JSON.parse(execFileSync('ffprobe',['-v','error','-select_streams','v:0',
   '-show_entries','frame=best_effort_timestamp_time','-of','json',input],{encoding:'utf8'}));
  assert.ok(metadata.frames.length>0);
  metadata.frames.forEach(({best_effort_timestamp_time:t},i)=>
   assert.ok(Math.abs(Number(t)-i/fps)<.0001,'Expected a constant frame rate matching the requested FPS'));
  side={frames:Array(metadata.frames.length).fill(null)};
 }else{
  side=JSON.parse(fs.readFileSync(input+'.parcels.json'));
  require('../../warehouse/parcel-analysis.js').parcelAnalysis(side,crypto.createHash('sha256').update(clip).digest('hex'));
  assert.ok(side.frames.length>0);
  assert.equal(side.us.length,side.frames.length);
  side.us.forEach((v,i)=>assert.ok(Math.abs(v-i*1e6/fps)<2));
 }
 assert.ok(!fs.existsSync(output),'Choose a fresh output file');
 const browser=await chromium.launch({channel:'chrome'});
 let encoder;
 try{
  const page=await browser.newPage();
  page.setDefaultTimeout(15000);
  await page.setContent('<video muted preload="auto"></video><canvas width="960" height="720"></canvas>');
  const detector=single?['dense-parcel-weights','parcel-quality-weights','carton-patch-weights','parcel-quality','dense-parcels']:[];
  await page.addScriptTag({path:path.join(__dirname,'../../vision/line-crossing.js')});
  for(const name of ['parcel-analysis',...detector,'dense-count','cluster-weights','cluster-boxes','mask-weights','parcel-masks','parcel-numbers','parcel-callouts']){
   await page.addScriptTag({path:path.join(__dirname,'../../warehouse',name+'.js')});
  }
  await page.evaluate(async ({src,duration})=>{
   window.belt=parcelNumbers();window.overlay=parcelOverlay();
   const v=document.querySelector('video');
   await new Promise((ok,fail)=>{v.onloadeddata=ok;v.onerror=()=>fail(Error('Video decode failed'));v.src=src});
   if(v.videoWidth*3!==v.videoHeight*4||Math.abs(v.duration-duration)>.005)throw Error('Expected a 4:3 clip matching the sidecar duration');
  },{src:'data:video/mp4;base64,'+clip.toString('base64'),duration:side.frames.length/fps});
  encoder=spawn('ffmpeg',['-v','error','-n','-f','image2pipe','-framerate',String(fps),'-vcodec','mjpeg','-i','-',
   '-an','-c:v','libx264','-preset','fast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',output],
   {stdio:['pipe','ignore','inherit']});
  const done=once(encoder,'close');
  const measurements=[];
  for(const [index,boxes] of side.frames.entries()){
   const jpg=await page.evaluate(async({index,boxes,masks,fps,single,multi})=>{
    const v=document.querySelector('video'),canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d');
    await new Promise((ok,fail)=>{
     const timer=setTimeout(()=>fail(Error('Frame seek timeout')),6000);
     v.onseeked=()=>{clearTimeout(timer);ok()};v.currentTime=(index+.5)/fps;
    });
    ctx.drawImage(v,0,0,960,720);
    const small=document.createElement('canvas');small.width=small.height=304;
    const c=small.getContext('2d');c.drawImage(v,0,0,304,304);
    const pixels=c.getImageData(0,0,304,304).data;
    if(single)boxes=(multi?multiSizeParcelBoxes:denseParcelBoxes)(pixels,304,304).map(b=>[b.x,b.y,b.w,b.h]);
    const ms=Math.round(index*1000/fps);
    const raw=belt.frame(boxes.map(([x,y,w,h],j)=>({x,y,w,h,runs:masks?.[j]})).sort((a,b)=>a.x+a.w/2-b.x-b.w/2),ms,true,152);
    const owner=masks?analysisMaskOwners(raw):parcelMasks(pixels,304,304,raw),sx=960/304,sy=720/304;
    const screen=raw.map(b=>({x:b.x*sx,y:b.y*sy,w:b.w*sx,h:b.h*sy}));
    const contours=parcelContours(owner,304,304,screen,0,0,sx,sy);
    const items=screen.map((b,j)=>({...b,id:raw[j].id,segment:true,volume:true,contour:contours[j],
      faces:cartonFaces(pixels,304,304,raw[j],4,owner,j+1)?.map(([x,y])=>[x*sx,y*sy])}));
    const stable=overlay.frame(items,ms,960,['Слева','По центру','Справа'],['#82caff','#ffd36b','#56efd0']);
    drawParcelCallouts(ctx,stable);
    ctx.fillStyle='#061728ed';ctx.fillRect(0,676,960,44);
    ctx.font='600 17px system-ui';ctx.fillStyle='#77e8d2';ctx.fillText(multi?'VISION SDK    /    ТРИ МАСШТАБА':single?'VISION SDK    /    ОДИН ПРОХОД · 224':'VISION SDK    /    СОРТИРОВКА',22,704);
    ctx.fillStyle='#eff6ff';ctx.fillText('В кадре  '+boxes.length+'     ·     Номера посылок',570,704);
    const layout=stable.map(({id,x,y,w,h,display})=>[id,x+w/2,y+h/2,display.slot?.x,display.slot?.y,display.slot?.width]);
    return [canvas.toDataURL('image/jpeg',.95).split(',')[1],layout];
   },{index,boxes,masks:side.masks?.[index],fps,single,multi});
   measurements.push(jpg[1]);
   if(!encoder.stdin.write(Buffer.from(jpg[0],'base64')))await once(encoder.stdin,'drain');
  }
  encoder.stdin.end();
  assert.equal((await done)[0],0);
  let pairs=0,jumps=0;const lengths=[],offsets=[];
  measurements.forEach((row,i)=>{
   for(const [id,cx,cy,x,y,width] of row){
    assert.ok(Number.isFinite(x)&&Number.isFinite(y));
    lengths.push(Math.hypot(Math.max(0,Math.abs(cx-x-width/2)-width/2),Math.max(0,Math.abs(cy-y-23)-23)));
    const prev=measurements[i-1]?.find(p=>p[0]===id);
    if(!prev)continue;
    pairs++;
    const residual=Math.hypot(x-prev[3]-(cx-prev[1]),y-prev[4]-(cy-prev[2]));
    offsets.push(residual);
    if(residual>16)jumps++;
   }
  });
  const percentile=(v,p)=>Math.round(v.sort((a,b)=>a-b)[Math.floor(v.length*p)]);
  console.log({pairs,offsetChangesOver16px:jumps,medianGapPx:percentile(lengths,.5),p95OffsetChangePx:percentile(offsets,.95)});
 }finally{
  if(encoder&&encoder.exitCode===null)encoder.kill();
  await browser.close();
 }
}
render(...process.argv.slice(2)).catch(err=>{console.error(err);process.exitCode=1});
