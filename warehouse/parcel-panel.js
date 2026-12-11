(()=>{
const el=id=>document.getElementById('belt'+id);
const video=el('Video'),screen=el('Screen'),ctx=screen.getContext('2d');
const small=document.createElement('canvas');small.width=540;small.height=304;
const sample=small.getContext('2d',{willReadFrequently:true});
const camera=el('Camera'),play=el('Play'),seek=el('Seek'),message=el('Message');
const clips=/*parcelMedia*/{};
const files={SLAM:'SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01',SICK:'SICK_measuring_gate_at_BRS2_Amazon_fulfilment_centre_in_Swindon',Fanuc:'Fanuc_robot_sorting_in_BRS2_Amazon_fulfilment_centre_in_Swindon'};
files['SLAM-2']=files.SLAM.replace('_01','_02');
files['Fanuc-2']=files.Fanuc+'_02';
if(clips.Printed)camera.add(new Option('Светлые пачки · вид сверху','Printed'),camera.querySelector('option[value="contrast"]'));
if(!Object.keys(clips).length){
  camera.replaceChildren(new Option('Открыть файл',''),new Option('Тест контраста','contrast'));
}
const states=['Слева','По центру','Справа'],colors=['#82caff','#ffd36b','#56efd0'];
let local,callback,localFile,analysis,request=0;
const offline=el('Offline');
const active=()=>offline.checked&&!!analysis;
const offlineMethod=()=>active()?analysis.method:false;
const belt=parcelNumbers(),overlay=parcelOverlay();
function resetNumbers(){
  belt.reset();overlay.reset();analysis?.reset();
  el('Passes').textContent='Прошло: 0';
  el('Numbers').textContent='Видимые номера —';
}
function newRun(){resetNumbers();paint()}
el('Line').oninput=el('Axis').onchange=el('Reset').onclick=newRun;
const actual=el('Actual'),save=el('Save'),records=new Map();
let source='',frame=null,localId=0;
const denseMode=()=>el('Dense').checked&&camera.value!=='contrast';
const multiSizeMode=()=>el('MultiSize').checked&&camera.value!=='contrast';
const singleMode=()=>el('Single').checked&&camera.value!=='contrast';
const qualityMode=()=>singleMode()&&el('Quality').checked;
const clusterMode=()=>(active()||multiSizeMode()||singleMode()||el('Cluster').checked)&&camera.value!=='contrast';
function summary(){
  let exact=0,error=0,under=0,over=0,lightError=0;
  let n=0,paired=0,baseError=0,calError=0;
  for(const row of records.values()){
    if(row.multi!==multiSizeMode()||row.quality!==qualityMode()||row.single!==singleMode()||row.offline!==offlineMethod()||row.dense!==denseMode()||row.cluster!==clusterMode())continue;
    n++;
    const diff=row.automatic-row.actual;
    if(row.cal?.value!=null){
      paired++;baseError+=Math.abs(diff);calError+=Math.abs(row.cal.value-row.actual);
    }
    lightError+=Math.abs(row.adjusted-row.actual);error+=Math.abs(diff);exact+=Number(!diff);
    under+=Number(diff<0);over+=Number(diff>0);
  }
  el('Export').disabled=!records.size;
  el('Summary').textContent=n?'Совпадения '+exact+' из '+n+' · Занижено '+under+' · Завышено '+over+' · Средняя абсолютная ошибка '+(error/n).toFixed(2)+(denseMode()||clusterMode()?'':' · С поправкой '+(lightError/n).toFixed(2)):'Поставьте видео на паузу и укажите число видимых посылок.';
  if(paired)el('Summary').textContent+=' · На '+paired+' проверенных кадрах ошибка до и после калибровки '+(baseError/paired).toFixed(2)+' → '+(calError/paired).toFixed(2);
}
function review(count,adjusted=count,cal=null){
  const valid=count!==undefined&&source&&video.paused&&!video.seeking&&video.readyState>=2;
  const ms=Math.round(video.currentTime*1000),key=source+'@'+ms+'@'+offlineMethod()+'@'+denseMode()+'@'+clusterMode()+'@'+singleMode()+'@'+qualityMode()+'@'+multiSizeMode();
  actual.disabled=!valid;
  if(!valid||frame?.key!==key)actual.value=valid?(records.get(key)?.actual??''):'';
  frame=valid?{key,source,ms,automatic:count,offline:offlineMethod(),adjusted,dense:denseMode(),cluster:clusterMode(),multi:multiSizeMode(),single:singleMode(),quality:qualityMode(),cal}:null;
  el('Estimate').textContent=multiSizeMode()?'Три масштаба · 224, 160 и 112. Проверьте маски крупных посылок.':singleMode()?'Один проход · экспериментальная модель. Проверьте маски и пропуски.':clusterMode()?'Маски посылок · проверьте границы соседних коробок.':denseMode()?(frame?(cal?.value!=null?'Сверок для поправки · '+cal.n:'Калибровка · '+(cal?.n??0)+' из 6 более ранних кадров'):'') : !frame?'На паузе появится вторая оценка с поправкой на освещение.':
    'По рамкам '+count+' · С поправкой на свет '+adjusted+(count===adjusted?'':' · Оценки расходятся, проверьте вручную.');
  save.textContent=frame&&records.has(key)?'Обновить':'Сверить';
  save.disabled=!frame||actual.value===''||!actual.validity.valid;
}
actual.oninput=()=>review(frame?.automatic,frame?.adjusted,frame?.cal);
save.onclick=()=>{
  if(!frame||save.disabled||video.seeking||!video.paused)return;
  records.set(frame.key,{...frame,actual:actual.valueAsNumber});
  review(frame.automatic,frame.adjusted,frame.cal);summary();
};
el('Export').onclick=()=>{
  const rows=['source,time_ms,automatic,actual,difference,light_count,light_difference,mode,calibration_samples,calibrated,calibrated_difference,estimate_method'];
  for(const r of records.values())rows.push([r.source,r.ms,r.automatic,r.actual,r.automatic-r.actual,r.dense||r.cluster?'':r.adjusted,r.dense||r.cluster?'':r.adjusted-r.actual,r.offline|| (r.dense?'dense':r.multi?'multi224-160-112':r.quality?'single224-quality':r.single?'single224':r.cluster?'cluster':'boxes'),r.cal?.n??'',r.cal?.value??'',r.cal?.value==null?'':r.cal.value-r.actual,r.cal?.value==null?'':r.cal.method||'regression'].join(','));
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([rows.join('\r\n')+'\r\n'],{type:'text/csv'}));
  a.download='parcel-counts.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
};
video.onseeking=()=>{resetNumbers();review()};
summary();

function clock(t){return Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')}
function currentBoxCount(){
  const [w,h]=beltRaster(video.videoWidth,video.videoHeight);
  if(!fallbackCanvas)fallbackCanvas=document.createElement('canvas');
  if(fallbackCanvas.width!==w||fallbackCanvas.height!==h){
    fallbackCanvas.width=w;fallbackCanvas.height=h;
  }
  const context=fallbackCanvas.getContext('2d',{willReadFrequently:true});
  context.drawImage(video,0,0,w,h);
  return beltParcels(context.getImageData(0,0,w,h).data,w,h).length;
}
let fallbackCanvas;
function paint(mediaTime){
  const contrast=camera.value==='contrast';
  if(!contrast&&video.readyState<2)return;
  const dense=denseMode();
  const [w,h]=contrast?[360,202]:dense||clusterMode()?[304,304]:beltRaster(video.videoWidth,video.videoHeight);
  let framePixels;
  function pixels(){
    if(framePixels)return framePixels;
    if(small.width!==w||small.height!==h){small.width=w;small.height=h}
    if(contrast){
      const value=Number(el('Shade').value);
      sample.fillStyle='rgb(90,90,90)';sample.fillRect(0,0,w,h);
      sample.fillStyle='rgb('+[value,value,value].join(',')+')';sample.fillRect(80,120,50,24);
      el('Value').textContent=value+' / 255 · лента 90 / 255';
    }else sample.drawImage(video,0,0,w,h);
    framePixels=sample.getImageData(0,0,w,h).data;
    beginParcelMaskFrame(framePixels);
    return framePixels;
  }
  const time=typeof mediaTime==='number'?mediaTime:video.currentTime;
  const vertical=el('Axis').value==='x',line=+el('Line').value/100*(vertical?w:h);
  const number=(row,t)=>belt.frame(row,t,vertical,line);
  const detector=multiSizeMode()?multiSizeParcelBoxes:singleMode()?(qualityMode()?denseParcelBoxes:originalParcelBoxes):clusterMode()?clusterParcels:beltParcels;
  const boxes=dense?[]:active()?analysis(time,video.seeking?null:number):detectFrame(detector,pixels(),w,h).objects;
  const count=dense?denseParcelCount(pixels(),w,h):boxes.length;
  const ratio=contrast?w/h:video.videoWidth/video.videoHeight;
  const dw=Math.min(screen.width,screen.height*ratio),dh=dw/ratio;
  const ox=(screen.width-dw)/2,oy=(screen.height-dh)/2;
  ctx.fillStyle='#08121b';ctx.fillRect(0,0,screen.width,screen.height);
  ctx.drawImage(contrast?small:video,ox,oy,dw,dh);
  let numbered=boxes;
  const ms=Math.round(time*1000);
  if(!contrast&&!dense&&!video.seeking){
    if(!active())numbered=belt.frame(boxes,ms,vertical,line,
      multiSizeMode()?box=>parcelAppearance(pixels(),w,h,box):undefined);
    const ratio=+el('Line').value/100;
    el('Passes').textContent='Прошло: '+belt.total;
    el('Numbers').textContent='Видимые номера '+(numbered.map(b=>'№'+b.id+(b.done?' ✓':'')).join(' · ')||'—');
    if(el('Overlay').checked){
      const x=ox+dw*ratio,y=oy+dh*ratio;
      ctx.save();ctx.beginPath();
      ctx.moveTo(vertical?x:ox,vertical?oy:y);
      ctx.lineTo(vertical?x:ox+dw,vertical?oy+dh:y);
      ctx.strokeStyle='#071a24aa';ctx.lineWidth=5;ctx.stroke();
      ctx.setLineDash([12,8]);ctx.strokeStyle='#91ffe6';ctx.lineWidth=3;ctx.stroke();ctx.restore();
    }
  }
  if(numbered.length){
    const masks=!contrast&&el('Masks').checked?(numbered[0].runs?analysisMaskOwners(numbered):parcelMasks(pixels(),w,h,numbered)):null;
    const contours=masks?parcelContours(masks,w,h,numbered,ox,oy,dw/w,dh/h):[];
    const items=numbered.map((box,i)=>{
      const state=Math.min(2,Math.floor(3*(box.x+box.w/2)/w));
      const volume=el('Volume').checked;
      const segment=clusterMode()&&!!contours[i];
      const corners=!contrast&&(volume||(masks&&!segment))?cartonFaces(pixels(),w,h,box,4,masks,i+1):null;
      const faces=corners?.map(([x,y])=>[ox+x*dw/w,oy+y*dh/h]);
      return {faces,exactMask:active()&&Array.isArray(box.runs),segment,volume,contour:contours[i],id:box.id,done:box.done,text:states[state],color:colors[state],
        x:ox+box.x*dw/w,y:oy+box.y*dh/h,w:box.w*dw/w,h:box.h*dh/h};
    });
    const visible=contrast||video.seeking?items:overlay.frame(items,ms,dw,states,colors,ox);
    if(video.paused)for(const b of visible)b.opacity=1;
    drawParcelCallouts(ctx,visible,el('Overlay').checked);
  }
  const cal=dense?calibrateParcels(records.values(),source,Math.round(video.currentTime*1000),count,currentBoxCount):null;
  el('Count').textContent=(dense?'Оценка: ':'В кадре: ')+count+
    (cal?.value!=null?(cal.method==='boxes'?' · Резерв по рамкам: ':' · После калибровки: ')+cal.value:'');
  if(contrast)return;
  review(count,!dense&&!clusterMode()&&video.paused&&!video.seeking?parcelLightCount(pixels(),w,h,4,count):count,cal);
  seek.value=video.currentTime;el('Time').textContent=clock(video.currentTime)+' / '+clock(video.duration);
}
const fpsLabel=el('Fps');
let firstUpdate,updates=0;
function resetFps(){
  firstUpdate=undefined;updates=0;fpsLabel.textContent='— FPS';
}
function tick(_,info){
  // Subscribe before inference so the browser can queue the next presented frame.
  if(!video.paused)callback=video.requestVideoFrameCallback(tick);
  paint(info?.mediaTime);
  if(!info)return;
  const now=performance.now();
  if(firstUpdate===undefined){firstUpdate=now;return}
  updates++;
  const elapsed=now-firstUpdate;
  if(elapsed>=1000){
    fpsLabel.textContent=(1000*updates/elapsed).toFixed(1)+' FPS';
    firstUpdate=now;updates=0;
  }
}
video.onseeking=video.onratechange=resetFps;
video.onplay=()=>{resetFps();play.textContent='Пауза';tick()};
video.onpause=()=>{video.cancelVideoFrameCallback(callback);play.textContent='Пуск';paint()};
video.onseeked=paint;
video.onloadeddata=()=>{
  seek.max=video.duration;play.disabled=seek.disabled=false;
  video.playbackRate=Number(el('Speed').value);
  message.textContent=(local?'Локальный файл · '+source:camera.value)+' · Автоматический подсчёт · '+video.videoWidth+' × '+video.videoHeight;
  // Present the paused first frame before drawing the hidden video onto the canvas.
  if(video.paused&&video.currentTime===0&&video.seekable.length)video.currentTime=0;
  else paint();
};
video.onerror=()=>{message.textContent='Не удалось открыть видео. Проверьте формат.'};
el('Quality').onchange=()=>{modeUI();review();paint()};
function modeUI(){
  el('QualityOption').hidden=!singleMode();
  resetNumbers();
  el('Gate').hidden=denseMode()||camera.value==='contrast';
  el('Overlay').disabled=denseMode();
  el('Volume').disabled=el('Masks').disabled=denseMode();
  el('DenseNote').hidden=!denseMode();
  el('StandardNote').hidden=denseMode();
  summary();
}
function load(file){
  resetFps();
  request++;localFile=file;analysis=null;offline.checked=false;
  el('Import').hidden=!file;el('Use').hidden=true;
  modeUI();
  source="";review();video.pause();play.disabled=seek.disabled=true;seek.value=0;
  play.textContent='Пуск';el('Time').textContent='0:00';el('Count').textContent='В зоне —';
  ctx.clearRect(0,0,1350,760);
  if(local)URL.revokeObjectURL(local);
  local=file?URL.createObjectURL(file):null;
  const contrast=camera.value==='contrast';
  el('Contrast').hidden=!contrast;el('Playback').hidden=contrast;
  el('Credit').hidden=!!local||!clips[camera.value]||camera.value==='Printed';
  el('PrintedCredit').hidden=camera.value!=='Printed';
  el('Source').href='https://commons.wikimedia.org/wiki/File:'+files[camera.value]+'.webm';
  const src=local||clips[camera.value];
  el('Review').hidden=contrast;
  if(src){source=local?'local-'+(++localId):camera.value;video.src=src;message.textContent='Загрузка…'}
  else{
    video.removeAttribute('src');video.load();
    if(contrast){
      message.textContent='Синтетический тест · одна прямоугольная упаковка. При одинаковой яркости граница исчезает.';
      paint();
    }else{
      message.textContent='Автоматический режим · выберите локальное видео конвейера.';
      ctx.fillStyle='#bfcede';ctx.font='26px system-ui';ctx.fillText('Откройте видео с посылками',54,390);
    }
  }
}
camera.onchange=()=>{el('File').value='';load()};
el('Shade').oninput=paint;
el('File').onchange=e=>{
  const file=e.target.files[0];if(!file)return;
  if(!camera.querySelector('option[value=""]'))camera.add(new Option('Локальное видео',''));
  camera.value='';load(file);
};
play.onclick=()=>video.paused?video.play().catch(()=>{message.textContent='Воспроизведение недоступно'}):video.pause();
el('Analysis').onchange=async e=>{
  const file=e.target.files[0],ticket=++request;
  e.target.value='';
  if(!file||!localFile)return;
  try{
    if(file.size>64*1024*1024)throw Error();
    const [json,bytes]=await Promise.all([file.text(),localFile.arrayBuffer()]);
    const hash=await crypto.subtle.digest('SHA-256',bytes);
    if(ticket!==request)return;
    analysis=parcelAnalysis(JSON.parse(json),Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join(''));
    el('Use').hidden=false;offline.checked=true;offline.onchange();
    message.textContent=analysis.method==='instance-masks'?'Загружены маски объектов':'Загружен анализ DINOv2';
  }catch{
    if(ticket===request)message.textContent='Проверьте файл анализа и соответствие видео';
  }
};
for(const id of ['Dense','Cluster','Single','MultiSize','Offline'])el(id).onchange=()=>{
  if(el(id).checked)for(const other of ['Dense','Cluster','Single','MultiSize','Offline'])if(id!==other)el(other).checked=false;
  modeUI();review();paint();
};
el('Overlay').onchange=el('Masks').onchange=paint;
el('Volume').onchange=paint;
el('Speed').onchange=e=>video.playbackRate=Number(e.target.value);
seek.oninput=()=>{video.pause();video.currentTime=+seek.value};
document.addEventListener('visibilitychange',()=>{if(document.hidden)video.pause()});
new MutationObserver(()=>{if(!screen.getClientRects().length)video.pause()}).observe(document.body,{subtree:true,attributes:true,attributeFilter:['hidden','open']});
load();
})();
