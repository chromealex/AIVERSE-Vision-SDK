<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vision SDK · Проверка сортировки</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;padding:32px 4vw;max-width:1480px;background:#09131f;color:#eef6ff;font:15px system-ui}
small{color:#66e8d2;font-weight:650;letter-spacing:2px}h1{font-size:clamp(23px,3vw,40px);margin:8px 0 16px}
nav,header,section,footer{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,section{justify-content:space-between}nav{margin:22px 0 16px}
button,select{background:#183045;border:1px solid #33516b;border-radius:8px;font:inherit;color:inherit;padding:8px 14px;cursor:pointer}
button:hover{background:#265270}input{accent-color:#69eed2}main{display:grid;grid-template-columns:1fr 1fr;gap:16px}
article{background:#102131;border-radius:12px;overflow:hidden}canvas{width:100%;display:block}
section{padding:13px 15px}p,footer,section span{color:#adc3d6;line-height:1.55}footer{margin-top:16px}
strong{color:#65ecd1}em{color:#ffd172;font-style:normal}a{color:#95d3ff}#pos{min-width:55px;text-align:center}
@media(max-width:750px){main{grid-template-columns:1fr}body{padding:18px}nav{gap:7px}}
</style>
<small>AIVERSE　/　VISION SDK　 /　CLIP_NAME</small>
<header><h1>Сортировка посылок</h1><div><strong>Совпало MATCHES</strong>　·　<em>Пропущено MISSES</em>　·　Лишних рамок EXTRA</div></header>
<nav><button id="prev" aria-label="Назад">←</button><b id="pos"></b><button id="next" aria-label="Вперёд">→</button>
<select id="filter"><option value="all">Все кадры</option><option value="miss">Есть пропуск</option><option value="extra">Лишняя рамка</option></select>
<label><input id="labels" type="checkbox" checked> Выноски</label><label><input id="volume" type="checkbox" checked> Грани 3D</label>
<label><input id="rect" type="checkbox"> Показать рамки</label></nav>
<main><article><section><b>Ручная разметка</b><span id="truth"></span></section><canvas id="a" width="912" height="684"></canvas></article>
<article><section><b>Vision SDK</b><span id="pred"></span></section><canvas id="b" width="912" height="684"></canvas></article></main>
<footer><b id="frame"></b><strong>Совпадение</strong><em>Пропуск</em><span style="color:#ff8792">Лишняя рамка</span></footer>
<p>Проверены 12 кадров через равные интервалы. Каждая рамка учитывается один раз при IoU ≥ 0,50. Контуры и грани служат для просмотра. Ручной разметки масок нет. Номера действуют в пределах кадра.</p>
<script>
/*DRAW*/
const [refWidth,refHeight]=/*RASTER*/;
const data=/*DATA*/,el=id=>document.getElementById(id);
let subset=data,n=0;
const source=document.createElement('canvas');source.width=source.height=304;
function draw(){
 const r=subset[n],ctx=source.getContext('2d'),im=ctx.createImageData(304,304),s=atob(r.rgb);
 for(let i=0,k=0;i<s.length;i+=3,k+=4){
  im.data[k]=s.charCodeAt(i);im.data[k+1]=s.charCodeAt(i+1);im.data[k+2]=s.charCodeAt(i+2);im.data[k+3]=255;
 }
 ctx.putImageData(im,0,0);
 const a=el('a').getContext('2d'),b=el('b').getContext('2d');
 for(const c of [a,b])c.drawImage(source,0,0,912,684);
 r.gt.forEach(([x,y,w,h],j)=>{
  for(const [color,line] of [['#061522',5],[r.detected[j]?'#65ecd1':'#ffd172',2.8]]){
   a.strokeStyle=color;a.lineWidth=line;a.strokeRect(x*912/refWidth,y*684/refHeight,w*912/refWidth,h*684/refHeight);
  }
 });
 const owner=new Uint16Array(304*304);
 for(let i=0;i<r.runs.length;i+=3)owner.fill(r.runs[i+1],r.runs[i],r.runs[i]+r.runs[i+2]);
 const boxes=r.boxes.map(o=>({x:o.x*3,y:o.y*2.25,w:o.w*3,h:o.h*2.25}));
 const contours=parcelContours(owner,304,304,boxes,0,0,3,2.25);
 const rect=el('rect').checked;
 drawParcelCallouts(b,boxes.map((box,i)=>({...box,id:i+1,segment:true,volume:el('volume').checked,
  contour:rect?null:contours[i],faces:rect?null:r.boxes[i].faces?.map(([x,y])=>[x*3,y*2.25]),
  color:r.boxes[i].hit?'#65ecd1':'#ff8792',text:r.boxes[i].hit?'Совпало':'Лишняя'})),el('labels').checked);
 el('truth').textContent='Посылок '+r.gt.length;
 el('pred').textContent='Рамок '+r.boxes.length+'　·　Совпало '+r.detected.filter(Boolean).length;
 el('frame').textContent='Кадр '+r.id;el('pos').textContent=(n+1)+' / '+subset.length;
}
const matches=(r,f)=>f==='all'||(f==='miss'?r.detected.includes(false):r.boxes.some(b=>!b.hit));
for(const opt of el('filter').options)opt.disabled=!data.some(r=>matches(r,opt.value));
el('filter').onchange=()=>{subset=data.filter(r=>matches(r,el('filter').value));n=0;draw()};
el('next').onclick=()=>{n=(n+1)%subset.length;draw()};
el('prev').onclick=()=>{n=(n+subset.length-1)%subset.length;draw()};
for(const id of ['labels','volume','rect'])el(id).onchange=draw;
draw();
</script></html>
