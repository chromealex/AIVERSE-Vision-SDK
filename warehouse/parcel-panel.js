(()=>{
const el=id=>document.getElementById('belt'+id);
const video=el('Video'),screen=el('Screen'),ctx=screen.getContext('2d');
const small=document.createElement('canvas');small.width=540;small.height=304;
const sample=small.getContext('2d',{willReadFrequently:true});
const camera=el('Camera'),play=el('Play'),seek=el('Seek'),message=el('Message');
const clips=/*parcelMedia*/{};
const files={SLAM:'SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01',SICK:'SICK_measuring_gate_at_BRS2_Amazon_fulfilment_centre_in_Swindon',Fanuc:'Fanuc_robot_sorting_in_BRS2_Amazon_fulfilment_centre_in_Swindon'};
const states=['На ленте','Рабочая зона','Выход'],colors=['#86caff','#ffd478','#65f3cd'];
let local,callback;
function clock(t){return Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')}
function paint(){
  if(video.readyState<2)return;
  sample.drawImage(video,0,0,540,304);
  const boxes=beltParcels(sample.getImageData(0,0,540,304).data,camera.value);
  ctx.drawImage(video,0,0,1350,760);
  const levels=[];
  if(el('Overlay').checked)for(const box of boxes){
    const x=box.x*2.5,y=box.y*2.5,w=box.w*2.5,h=box.h*2.5;
    const color=colors[box.state],title=states[box.state];
    ctx.lineWidth=3;ctx.strokeStyle=color;ctx.strokeRect(x,y,w,h);
    ctx.font='600 19px system-ui';
    const width=Math.ceil(ctx.measureText(title).width)+22;
    const lx=Math.max(2,Math.min(1348-width,x+w/2-width/2));
    let row=0;while(levels[row]>lx-6)row++;levels[row]=lx+width;
    const ly=Math.min(422,y-44)-row*38;
    ctx.beginPath();ctx.moveTo(x+w/2,y);ctx.lineTo(lx+width/2,ly+30);ctx.lineWidth=1.5;ctx.stroke();
    ctx.fillStyle=color;ctx.beginPath();ctx.roundRect(lx,ly,width,32,6);ctx.fill();
    ctx.fillStyle='#061522';ctx.fillText(title,lx+11,ly+23);
  }
  el('Count').textContent='В зоне: '+boxes.length;
  seek.value=video.currentTime;el('Time').textContent=clock(video.currentTime)+' / '+clock(video.duration);
}
function tick(){paint();if(!video.paused)callback=video.requestVideoFrameCallback(tick)}
video.onplay=()=>{play.textContent='Пауза';tick()};
video.onpause=()=>{video.cancelVideoFrameCallback(callback);play.textContent='Пуск';paint()};
video.onseeked=paint;
video.onloadeddata=()=>{
  seek.max=video.duration;play.disabled=seek.disabled=false;
  video.playbackRate=Number(el('Speed').value);
  message.textContent='Камера '+camera.value+' · '+(local?'Локальный файл. Проверьте соответствие ракурса.':'Демо с наложением рамок'+(camera.value==='Fanuc'?' · копия 540p без звука':''));
  paint();
};
video.onerror=()=>{message.textContent='Не удалось открыть видео. Проверьте формат.'};
function load(file){
  video.pause();play.disabled=seek.disabled=true;seek.value=0;
  play.textContent='Пуск';el('Time').textContent='0:00';el('Count').textContent='В зоне —';
  ctx.clearRect(0,0,1350,760);
  if(local)URL.revokeObjectURL(local);
  local=file?URL.createObjectURL(file):null;
  el('Source').href='https://commons.wikimedia.org/wiki/File:'+files[camera.value]+'.webm';
  const src=local||clips[camera.value];
  if(src){video.src=src;message.textContent='Загрузка…'}
  else{video.removeAttribute('src');video.load();ctx.fillStyle='#bfcede';ctx.font='26px system-ui';ctx.fillText('Откройте запись камеры '+camera.value,54,390)}
}
camera.onchange=()=>{el('File').value='';load()};
el('File').onchange=e=>{
  const file=e.target.files[0];if(!file)return;
  const name=Object.keys(files).find(key=>file.name.toLowerCase()===key.toLowerCase()+'.webm');
  if(name)camera.value=name;load(file);
};
play.onclick=()=>video.paused?video.play().catch(()=>{message.textContent='Воспроизведение недоступно'}):video.pause();
el('Overlay').onchange=paint;
el('Speed').onchange=e=>video.playbackRate=Number(e.target.value);
seek.oninput=()=>{video.pause();video.currentTime=+seek.value};
document.addEventListener('visibilitychange',()=>{if(document.hidden)video.pause()});
new MutationObserver(()=>{if(!screen.getClientRects().length)video.pause()}).observe(document.body,{subtree:true,attributes:true,attributeFilter:['hidden','open']});
load();
})();
