<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AIVERSE Vision · Вход в магазин</title>
<style>
*{box-sizing:border-box}body{margin:4vh auto;padding:0 3vw;background:#09121d;color:#eef6ff;font:16px/1.5 system-ui;max-width:1450px}
header,nav,section,footer{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header{justify-content:space-between}
b,a,button[aria-pressed=true]{color:#64edce}button{font:inherit;background:#182839;color:white;border:1px solid #354658;border-radius:8px;padding:8px 15px;cursor:pointer}
button[aria-pressed=true]{border-color:currentColor}article{flex:1;min-width:min(100%,390px);background:#122130;border-radius:14px;overflow:hidden}
video{display:block;width:100%;aspect-ratio:4/3;background:#000}h2,p{margin:12px 18px;font-size:16px}article+article h2{color:#64edce}
footer{margin:16px 0}input{flex:1;accent-color:#64edce}small{display:block;color:#a9bdd1;margin:10px 0}output{font-variant-numeric:tabular-nums}h1{font-size:clamp(22px,3vw,38px);margin:8px 0 18px}
</style>
<b>AIVERSE &nbsp; / &nbsp; VISION SDK &nbsp; · &nbsp; 0.7.34</b>
<header><h1>Люди у входа в магазин</h1><nav><button data-view="cor">Коридор</button><button data-view="front">Витрина</button></nav></header>
<section><article><h2>Базовый проход</h2><video muted playsinline></video><p></p></article>
<article><h2>С дополнительной проверкой</h2><video muted playsinline></video><p></p></article></section>
<footer><button id="play">Смотреть</button><input id="seek" type="range" min="0" max="7.92" step=".08" value="0" aria-label="Время"><output></output></footer>
<small>Видео показывают одни и те же 8 секунд. Номера действуют только внутри каждого ролика. Статистика под видео охватывает 66 контрольных кадров за всю запись. Каждый человек учитывается отдельно в каждом кадре.</small>
<small><a href="detail-entrance.json">Покадровый отчёт</a> · <a href="detail-prior.json">Проверка на трёх прежних записях</a></small>
<small>EC Funded CAVIAR project/IST 2001 37540, <a href="https://homepages.inf.ed.ac.uk/rbf/CAVIAR/">CAVIAR</a> · <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA</a>. Фрагменты увеличены и размыты, добавлены скелеты и подписи.</small>
<script>
const data=REPORT_DATA;
const videos=[...document.querySelectorAll('video')], [a,b]=videos, play=document.querySelector('#play'), seek=document.querySelector('#seek'), time=document.querySelector('output');
function pause(){videos.forEach(v=>v.pause());play.textContent='Смотреть'}
function show(t){seek.value=t;time.value=t.toFixed(2)+' / 8,00 с'}
function move(t){videos.forEach(v=>v.currentTime=t);show(t)}
function select(key){
 pause();show(0);
 document.querySelectorAll('nav button').forEach(el=>el.setAttribute('aria-pressed',el.dataset.view===key));
 videos.forEach((v,i)=>{
 v.src=(i?'detail-':'')+key+'.mp4';
 const r=data[key][i?'detail':'combined'];
 v.nextElementSibling.textContent='Найдено '+r.matched+' из '+r.reference+' · Без совпадения '+r.unmatched+' · Группы целиком '+r.complete+' из '+r.groups+(r.shoulders?' · Плечи '+r.hits+' из '+r.shoulders:' · Видимые плечи не размечены');
 });
}
document.querySelectorAll('nav button').forEach(el=>el.onclick=()=>select(el.dataset.view));
seek.oninput=()=>{pause();move(+seek.value)};
play.onclick=()=>{if(!a.paused)return pause();if(a.ended||b.ended)move(0);play.textContent='Пауза';Promise.all(videos.map(v=>v.play())).catch(pause)};
a.ontimeupdate=()=>{if(!a.paused){show(a.currentTime);if(Math.abs(a.currentTime-b.currentTime)>.08)b.currentTime=a.currentTime}};
a.onended=b.onended=pause;select('cor');
</script></html>
