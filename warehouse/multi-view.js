(()=>{
const $=id=>document.getElementById(id);
const cards=[], screens=[], videos=[], belts=[], buffers=[];
if(self!==top)document.querySelector('header a').hidden=true;
const tracker=multiCamera();
const colors=['#73caff','#ffd06a','#5defca','#daafff','#ff9780'];
const sample=[[[86,68],[714,68],[766,400],[34,400]],[[735,363],[58,408],[156,102],[620,60]]];
let maps=[],corners=[],mode='demo',data=null,playing=true,t=0,last=performance.now(),cal=-1,from=0,to=12;
function status(s,bad=false){$('status').textContent=s;$('status').className=bad?'error':''}
let lastStamp=-1;
function reset(){lastStamp=-1;tracker.reset();belts.forEach(b=>b.reset());for(const k of ['visible','total','shared','pending'])$(k).textContent='0';$('legend').replaceChildren()}
function pause(){playing=false;videos.forEach(v=>v.pause());$('play').textContent='Пуск'}
function path(c,p,fill,stroke){
 c.beginPath();p.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.closePath();
 if(fill){c.fillStyle=fill;c.fill()}if(stroke){c.strokeStyle=stroke;c.stroke()}
}
function backdrop(c,i){
 const map=maps[i].unproject;
 c.fillStyle='#142332';c.fillRect(0,0,800,450);
 path(c,corners[i],'#253b49','#476375');
 for(let k=0;k<=10;k++)for(const p of [[[0,k/10],[1,k/10]],[[k/10,0],[k/10,1]]])
   path(c,p.map(map),null,'#334d60');
 for(const y of [.11,.89])path(c,[[0,y],[1,y]].map(map),null,'#d7ad58');
}
function synthetic(i,sec){
 const p=.5-.39*Math.cos(sec*Math.PI/6);
 const items=[['Посылка',p,.24],['Сотрудник',1-p,.53],['Тележка',.2+.55*p,.77]];
 return items.flatMap(([category,u,v],k)=>{
   if(i===1&&k===1&&sec>4&&sec<5.1)return [];
   const [x,y]=maps[i].unproject([u,v]),h=[32,76,45][k],w=[50,34,65][k];
   return [{category,localId:(i?24-k:5+k),box:[x-w/2,y-h,w,h],foot:[x,y],kind:k}];
 }).sort((a,b)=>a.box[0]-b.box[0]);
}
function icon(c,{kind,box:[x,y,w,h]}){
 c.save();c.translate(x,y);
 if(kind===1){
  c.fillStyle='#ffd2a5';c.beginPath();c.arc(w/2,9,8,0,7);c.fill();
  c.fillStyle='#e29136';c.fillRect(4,20,w-8,30);c.fillStyle='#f8e98f';c.fillRect(4,36,w-8,5);
  c.fillStyle='#80a1b9';for(const left of [6,21])c.fillRect(left,50,7,26);
 }else{
  c.fillStyle=kind?'#58a1a7':'#ba8144';c.fillRect(1,8,w-2,h-10);
  c.fillStyle=kind?'#a2e3d8':'#ecc084';c.fillRect(1,1,w-2,9);
  c.fillStyle=kind?'#163044':'#ffe0a6';if(kind){for(const left of [7,w-15])c.fillRect(left,h-8,10,8)}else c.fillRect(w/2-3,1,6,h-3);
 }
 c.restore();
}
function draw(c,o){
 const [x,y,w,h]=o.box,id=o.globalId,color=id?colors[(id-1)%colors.length]:'#bdc6cf';
 const label=id?'№'+String(id).padStart(2,'0')+'  '+o.category:o.state==='outside'?'Вне зоны':'Уточняется';
 c.lineWidth=2;c.strokeStyle=color;c.strokeRect(x-3,y-3,w+6,h+6);
 c.font='600 17px system-ui';const width=Math.min(265,c.measureText(label).width+24);
 const a=Math.max(2,Math.min(798-width,x+w/2-width/2)),b=Math.max(2,Math.min(416,y>50?y-47:y+h+12));
 c.beginPath();c.moveTo(x+w/2,y>50?y-3:y+h+3);c.lineTo(a+width/2,b+16);c.stroke();
 c.fillStyle='#081724';c.beginPath();c.roundRect(a,b,width,32,8);c.fill();c.stroke();c.fillStyle=color;c.fillText(label,a+12,b+22,width-20);
}
function getRows(i){
 const video=videos[i],ms=video.currentTime*1000;
 if(data){
  const frames=data[i];let l=0,r=frames.length;
  while(l<r){const m=(l+r)>>1;if(frames[m].ms<ms)l=m+1;else r=m}
  const nearest=[frames[l-1],frames[l]].filter(Boolean).sort((a,b)=>Math.abs(a.ms-ms)-Math.abs(b.ms-ms))[0];
  if(!nearest||Math.abs(nearest.ms-ms)>80)return {rows:[],stamp:ms};
  return {stamp:nearest.ms,rows:nearest.objects.map(o=>({...o,box:o.box.map((v,k)=>v*(k%2?450:800)),foot:o.foot&&[800*o.foot[0],450*o.foot[1]]}))};
 }
 const buf=buffers[i],[w,h]=beltRaster(video.videoWidth,video.videoHeight);
 if(buf.width!==w||buf.height!==h){buf.width=w;buf.height=h}
 const c=buf.getContext('2d',{willReadFrequently:true});c.drawImage(video,0,0,w,h);
 const boxes=beltParcels(c.getImageData(0,0,w,h).data,w,h);
 return {stamp:ms,rows:belts[i].frame(boxes,Math.round(ms),true,w/2).map(b=>({localId:b.id,category:'Посылка',box:[800*b.x/w,450*b.y/h,800*b.w/w,450*b.h/h]}))};
}
const offset=i=>Number(cards[i].querySelector('.offset').value)||0;
function render(){
 const demo=mode==='demo';
 const views=screens.map((canvas,i)=>{
  const c=canvas.getContext('2d');c.lineWidth=1;
  if(demo)backdrop(c,i);
  else{
   c.clearRect(0,0,800,450);
   if(videos[i].readyState>=2)c.drawImage(videos[i],0,0,800,450);
   if(corners[i].length)path(c,corners[i],null,'#65ffe1');
   if(cal>=0)corners[i].forEach(([x,y],j)=>{c.fillStyle='#65ffe1';c.beginPath();c.arc(x,y,11,0,7);c.fill();c.fillStyle='#071823';c.font='bold 14px system-ui';c.fillText(j+1,x-4,y+5)});
   if(cal>=0||videos.some(v=>v.readyState<2||v.seeking)||!maps.length)return null;
  }
  const {rows:obs,stamp}=demo?{rows:synthetic(i,t),stamp:t*1000}:getRows(i);
  if(demo)obs.forEach(o=>icon(c,o));
  return {camera:String(i+1),ms:Math.max(0,stamp-(demo?0:offset(i))),objects:obs.map(o=>{
   const [x,y,w,h]=o.box;return {...o,point:maps[i].project(o.foot||[x+w/2,y+h])||[-1,-1]};
  })};
 });
 $('time').value=t;$('clock').textContent=t.toFixed(2)+' с';
 if(views.some(v=>!v))return;
 const stamps=views.map(v=>v.ms);
 if(Math.max(...stamps)-Math.min(...stamps)>80){
  $('visible').textContent=$('shared').textContent='—';$('pending').textContent='—';$('legend').replaceChildren();
  status('Кадры не синхронизированы. Проверьте сдвиг и частоту детекций.',true);return;
 }
 const current=Math.max(...views.map(v=>v.ms));
 if(current<lastStamp){status('Ожидание синхронного кадра…');return}
 lastStamp=current;
 const objects=tracker.frame(views),unique=new Map();let pending=0;
 objects.forEach(({objects},i)=>objects.forEach(o=>{
  draw(screens[i].getContext('2d'),o);
  if(o.globalId)unique.set(o.globalId,o);else pending++;
 }));
 $('total').textContent=tracker.total;$('visible').textContent=unique.size;
 $('shared').textContent=[...unique.values()].filter(o=>o.state==='shared').length;$('pending').textContent=pending;
 $('legend').replaceChildren(...[...unique].sort(([a],[b])=>a-b).map(([id,o])=>{
  const s=document.createElement('span');s.style.color=colors[(id-1)%colors.length];
  s.textContent='№'+String(id).padStart(2,'0')+'  '+o.category;return s;
 }));
 status(demo?'Синтетическое демо':
   data?'Категории и локальные номера из файла детекций.':'Распознавание посылок.');
}
function range(){
 from=Math.max(...videos.map((v,i)=>-offset(i)/1000));
 to=Math.min(...videos.map((v,i)=>v.duration-offset(i)/1000));
 if(!Number.isFinite(to)||from>=to){status('Нет общего интервала записей.',true);return false}
 $('time').min=from;$('time').max=to;return true;
}
function seek(sec){
 pause();reset();t=Math.max(from,Math.min(to,sec));
 if(mode!=='demo')videos.forEach((v,i)=>{if(v.readyState)v.currentTime=Math.max(0,t+offset(i)/1000)});
 render();
}
function calibrate(){
 if(mode==='demo'||videos.some(v=>!v.videoWidth)){status('Сначала выберите видео для каждой камеры.',true);return}
 pause();if(!range())return;
 reset();cal=0;maps=[];corners=cards.map(()=>[]);seek(from);status('Камера 1 · Отметьте 4 угла общей зоны по периметру.');
}
function addCamera(){
 const i=cards.length;
 const card=$('camera-card').content.firstElementChild.cloneNode(true);
 document.querySelector('.views').append(card);
 const canvas=card.querySelector('canvas'),v=card.querySelector('video');
 card.querySelector('b').textContent='Камера '+(i+1);
 card.querySelector('small').textContent=mode==='demo'?'Демо':'Выберите файл';
 card.querySelector('.offset').parentElement.hidden=i===0;
 cards.push(card);screens.push(canvas);videos.push(v);
 belts.push(parcelNumbers());buffers.push(document.createElement('canvas'));
 if(mode==='demo'){
  corners.push(sample[i%sample.length]);maps.push(floorMap(corners[i]));
 }else{
  pause();data=null;cal=-1;maps=[];corners=cards.map(()=>[]);reset();
  status('Выберите видео для добавленной камеры.');
 }
 card.querySelector('.offset').onchange=()=>{
  if(mode==='files'){pause();if(range())seek(from)}
 };
 canvas.onclick=e=>{
 if(i!==cal)return;
 const r=canvas.getBoundingClientRect();corners[i].push([(e.clientX-r.left)*800/r.width,(e.clientY-r.top)*450/r.height]);
 if(corners[i].length===4){
  try{maps[i]=floorMap(corners[i])}catch{corners[i]=[];status('Углы должны идти по периметру. Повторите разметку.',true);render();return}
  if(i+1<cards.length){cal=i+1;status('Камера '+(cal+1)+' · Отметьте те же четыре точки в том же порядке.')}
  else{cal=-1;reset()}
 }
 render();
};
 card.querySelector('.source').onchange=e=>{
  const f=e.target.files[0];if(!f)return;
  pause();mode='files';data=null;cal=-1;maps=[];corners=cards.map(()=>[]);reset();
  if(v.src)URL.revokeObjectURL(v.src);
  v.src=URL.createObjectURL(f);card.querySelector('small').textContent=f.name;
  cards.forEach((other,j)=>{if(!videos[j].src)other.querySelector('small').textContent='Выберите файл'});
  status('Загрузите видео и отметьте общую зону.');e.target.value='';render();
 };
 v.onloadeddata=()=>{if(mode==='files'&&videos.every(q=>q.readyState>=2)&&!maps.length)calibrate();else render()};
 v.onseeked=()=>{if(!playing)render()};
 v.onerror=()=>{pause();status('Не удалось декодировать видео.',true)};
 render();
}
$('add-camera').onclick=addCamera;
$('file').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;e.target.value='';
 if(mode==='demo'||videos.some(v=>!v.videoWidth)){status('Сначала загрузите видео для каждой камеры.',true);return}
 pause();const sources=videos.map(v=>v.src);
 try{
  const {cameras}=JSON.parse(await file.text());
  if(sources.length!==videos.length||sources.some((s,i)=>s!==videos[i].src))return;
  if(!Array.isArray(cameras)||cameras.length!==videos.length)throw Error();
  for(const rows of cameras){
   if(!Array.isArray(rows)||!rows.length)throw Error();
   let prev=-1;
   for(const {ms,objects} of rows){
    if(!Number.isFinite(ms)||ms<0||ms<=prev||!Array.isArray(objects))throw Error();prev=ms;
    const valid=(p,n)=>Array.isArray(p)&&p.length===n&&p.every(x=>Number.isFinite(x)&&x>=0&&x<=1);
    for(const o of objects){
     if(!valid(o.box,4)||o.foot!==undefined&&!valid(o.foot,2))throw Error();
     const [x,y,w,h]=o.box;if(w*h===0||x+w>1.000001||y+h>1.000001)throw Error();
    }
    multiCamera().frame([{camera:'check',ms,objects:objects.map(o=>({...o,point:[0,0]}))}]);
   }
  }
  data=cameras;reset();render();if(cal>=0)status('Детекции загружены. Завершите разметку общей зоны.');
 }catch{status('Проверьте время, локальные номера и координаты в JSON.',true)}
};
$('play').onclick=async()=>{
 if(playing){pause();return}
 if(mode==='files'){
  if(cal>=0||maps.length!==videos.length||!range()){status('Загрузите записи и завершите разметку общей зоны.',true);return}
  if(t>=to-.01)seek(from);
  try{await Promise.all(videos.map(v=>v.play()))}catch{pause();status('Браузер не смог запустить записи.',true);return}
 }
 playing=true;last=performance.now();$('play').textContent='Пауза';
};
$('restart').onclick=()=>seek(from);
$('time').oninput=e=>seek(+e.target.value);
$('demo').onclick=()=>location.reload();$('calibrate').onclick=calibrate;
function tick(now){
 try{
  if(playing){
   if(mode==='demo'){t+=(now-last)/1000;if(t>=to){t=0;reset()}}
   else{
    t=videos[0].currentTime;
    if(videos.some(v=>v.ended)||t>=to){pause();return}
    videos.forEach((v,i)=>{
     const target=t+offset(i)/1000;
     if(i&&!v.seeking&&Math.abs(v.currentTime-target)>.08)v.currentTime=Math.max(0,target);
    });
   }
   render();
  }
 }catch(err){pause();status(err.message,true)}
 finally{last=now;requestAnimationFrame(tick)}
}
addCamera();
requestAnimationFrame(tick);
})();
