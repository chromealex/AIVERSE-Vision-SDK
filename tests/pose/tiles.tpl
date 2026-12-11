<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Проверка поз в общем плане</title>
<style>*{box-sizing:border-box}body{background:#071521;color:#edf7fb;font:16px/1.5 -apple-system,BlinkMacSystemFont,Arial;margin:0}main{max-width:1180px;margin:2vh auto;padding:24px}header{font-weight:600;letter-spacing:2px;color:#75ffc4;font-size:12px}h1{font-size:clamp(23px,3vw,34px);line-height:1.2;margin:8px 0 24px}section{display:grid;grid-template-columns: minmax(0,1.65fr) minmax(260px,1fr);gap:24px}video{width:100%;height:50vh;border-radius:12px;background:#03090b}button{background:#13272f;font:inherit;border:1px solid #26424d;border-radius:10px;padding:8px 12px;color:#fff;text-align:left;cursor:pointer;margin:0 6px 8px 0}button[aria-pressed=true]{border-color:#75ffc4;color:#75ffc4}p,footer{font-size:15px;color:#abc1ce}a{color:#8ce4e1}footer{margin-top:16px}img{width:100%;max-height:85vh;object-fit:contain}h2{font-size:21px;margin:18px 0 10px}strong{color:#75ffc4}#scores{font-variant-numeric:tabular-nums}nav{margin-bottom:14px}aside{background:#10222f;border-radius:12px;padding:4px 16px 12px}#counts{font-size:20px}@media(max-width:700px){section{grid-template-columns:1fr}video{height:42vh}main{padding:14px}}#group{font-weight:600;color:#f5fafc}#frames small{display:block;color:#ffce81;font-size:13px}#frames small.complete{color:#75ffc4}#frames button{vertical-align:top}#frames{display:flex;flex-wrap:wrap}#frames .detail{color:#accbd9}</style>
<main><header>ЭРГОНОМИКА &nbsp; / &nbsp; 5 ЗАПИСЕЙ &nbsp; / &nbsp; 157 КАДРОВ</header><h1>Проверка поз на общем плане</h1>
<nav></nav><section><div style="min-width:0"><video controls autoplay muted playsinline loop></video>
<div id="compare" hidden><label><input id="steady" type="checkbox" checked> Стабилизация видео</label>
<p id="badgeMotion"></p><p id="jointMotion"></p><a href="stability.json">Измерения по пяти записям</a></div></div><aside>
<h2 id="title"></h2><strong id="counts"></strong><p id="rect"></p><p id="group"></p><p id="misses"></p><p id="points"></p><p id="speed"></p><p id="timing"></p><p id="export"></p><strong id="rateCheck"></strong><p id="desc"></p></aside></section>
<p>В показателях распознавания слева указан результат на полном кадре, справа добавлена обработка перекрывающихся фрагментов. В показателях стабилизации стрелка сравнивает исходную и сглаженную отрисовку. Имена и перемещения не сохраняются. Номер и цвет закрепляются за скелетом в пределах ролика. После долгого пропуска возможен новый номер. Готовые видео воспроизводятся с частотой 12 кадров/с.</p>
<h2>Сверка с ручной разметкой</h2><div id="frames"></div><p id="scores"></p><a id="zoom"><img alt="Ручная разметка и автоматическая оценка позы"></a>
<p>Слева отмечены видимые фигуры или различимые суставы. Рамки ограничивают только проверяемую выборку. Справа показан расчёт без ручных областей. Сустав засчитывается в пределах 10% высоты рамки. Если нет ручных точек, точность суставов не оценивается.</p>
<footer><a href="readiness.json">Проверка критериев</a> · <a href="results.json">Подробные результаты</a> · <a href="frames.jsonl">Все кадры</a> · <a href="../SOURCES.txt">Авторы и лицензии</a></footer></main>
<script>
const data=##RESULTS##,labels={'dock-1':['Склад 1','На дальнем плане видны и другие люди. Наличие одной позы не означает, что все люди найдены.'], 'dock-2':['Склад 2','Мелкие фигуры частично закрыты стеллажами. На этих кадрах надёжных ориентиров для суставов нет.'],shop:['Магазин','Сравнение учитывает попадание в отдельные ручные рамки. Дополнительные позы вне разметки требуют отдельной проверки.'],new:['Багажная лента','Отдельная запись с частично закрытыми фигурами. Количество кадров с позами не измеряет число уникальных людей.'],empty:['Контроль','Людей в кадре нет. Любая показанная поза считается ошибкой.']};
const $=s=>document.querySelector(s),v=$('video');function btn(node,txt,f){const b=document.createElement('button');node.append(b);b.textContent=txt;b.onclick=()=>{for(const t of node.children)t.setAttribute('aria-pressed',String(t===b));f()}}
for(const [k,[label,info]] of Object.entries(labels))btn($('nav'),label,()=>{
 const item=data[k],rows=item.pairs,visible=t=>item.decoded-(t['0']||0);
 const stability=item.stability,toggle=$('#steady');
 $('#compare').hidden=!stability;
 toggle.checked=true;
 function switchVideo(time,playing){
  v.autoplay=playing;
  v.onloadedmetadata=()=>{
   v.currentTime=Math.min(time,Math.max(0,v.duration-1/24));
   if(playing)v.play().catch(()=>{});else v.pause();
  };
  v.src=(toggle.checked?'':'original/')+k+'.mp4';
 }
 toggle.onchange=()=>switchVideo(v.currentTime,!v.paused);
 switchVideo(0,true);
 $('#title').textContent=label;$('#desc').textContent=info;
 if(stability){
  const {original:a,steady:b,joints:j}=stability;
  $('#badgeMotion').textContent=(a.pairs?'Смещения подписи более чем на 8 пикселей — '+a.jumpsOver8Px+' → '+b.jumpsOver8Px+' из '+a.pairs+' сравнений.':'Нет соседних кадров с общей позицией подписи.')+
   ' Число поз менялось '+b.countChanges+' раз.';
  const m=stability.local;
  if(m && m.localPairs) $('#badgeMotion').textContent+=' При смещении центра фигуры под тем же номером менее чем на 56 пикс. скачков было '+m.localJumps+' из '+m.localPairs+'.';
  if(m && m.labels) $('#badgeMotion').textContent+=' Средняя длина линии выноски — '+m.meanLeaderPx+' пикс., максимальная — '+m.maxLeaderPx+' пикс.';
  $('#jointMotion').textContent=j.samples?'Среднее отклонение сустава от середины соседних кадров — '+j.rawDeviationPx.toFixed(2)+' → '+j.displayedDeviationPx.toFixed(2)+' пикс. Учитывается и движение. Сравнение по номеру подписи, без установления личности.':'Нет трёх последовательных кадров для оценки сглаживания суставов.';
 }
 $('#counts').textContent=(k==='empty'?'Ошибочные кадры':'Кадры с позами')+' · '+visible(item.before_hist)+' → '+visible(item.after_hist)+' из '+item.decoded;
 $('#rect').textContent=item.manual?'Попадания в ручные рамки — '+item.before+' → '+item.after+' из '+item.manual+'.':'';
 const m=item.audit;
 $('#group').textContent=m.groupFrames?'Все размеченные фигуры найдены в '+m.groupComplete+' из '+m.groupFrames+' групповых кадров. Частично — '+m.groupPartial+'. Ни одной — '+m.groupNone+'.':'';
 $('#group').hidden=!m.groupFrames;
 $('#misses').textContent=k==='empty'?'Ложных поз за весь ролик — '+m.falseOnEmpty:'Пропущено фигур — '+m.missed+'. Поз без пары на кадрах с рамками — '+m.unverified+'.';
 $('#points').textContent=item.points?'Суставы в допуске — '+item.hits_before+' → '+item.hits_after+' из '+item.points+'.':'';
 const device=item.provider==='coreml'?'Core ML + CPU':'CPU';
 $('#export').textContent=device+(item.reuse_empty_tiles?' · Пропущено повторных проверок пустых участков — '+m.skippedEmptyTiles:'')+(item.parallel_grid?' · Параллельная проверка дальних фигур':'')+(item.fast_batches?' · Параллельная обработка пакетов':'')+(item.batch_tiles?' · По 5 фрагментов за вызов':'')+(m.exportFps?' · Обработка с записью видео и кадров для проверки — '+m.exportFps.toFixed(2)+' кадра/с.':'');
 $('#speed').textContent=(item.retail_grid?'Дополнительный поиск по всему кадру. На размеченных кадрах совпало '+m.priorMatched+' → '+m.matched+' из '+m.figures+' фигур. Дополнительных поз по всем кадрам ролика — '+m.gridAdded+'. ':'')+(item.confirm_nearby?'Подтверждено по соседним кадрам — '+item.audit.confirmed+'. ':'')+(item.small_poses?'Маленькие фигуры проверяются на двух перекрывающихся фрагментах. ':'')+(item.mirror_check?'Повторная проверка на зеркальных фрагментах. ':'')+(item.verify_moderate?'Дополнительная проверка включена. ':'')+'Сторона фрагмента — '+Math.round(item.fraction*100)+'% длинной стороны кадра. Расчёт — '+item.base_fps+' → '+item.experiment_fps+' кадра/с. С отрисовкой — '+item.including_render_fps+' кадра/с.';
 const check=$('#rateCheck');
 check.textContent=m.exportFps==null?'Нет замера скорости экспорта':m.exportFps>=12?'Экспорт достигает 12 кадров/с':'Экспорт медленнее 12 кадров/с';
 check.style.color=m.exportFps>=12?'#63eaca':'#ffce72';
 const cost=item.audit.latency;
 $('#timing').textContent='В среднем на кадр — '+cost.meanFullMs.toFixed(1)+' мс на общий план, '+cost.meanTilesMs.toFixed(1)+(item.fast_batches?' мс дополнительно на фрагменты и ':' мс на фрагменты и ')+cost.meanRenderMs.toFixed(1)+' мс на отрисовку. В бюджет 12 кадров/с уложились '+cost.withinBudget+' из '+item.decoded+' кадров. У 95% кадров время обработки не превысило '+cost.p95Ms.toFixed(1)+' мс. Без чтения, записи и ожидания следующего кадра.';

 if(cost.meanGridWorkMs!=null) $('#timing').textContent+=' Фоновый проход занял '+cost.meanGridWorkMs.toFixed(1)+' мс. Ожидание результата и объединение поз заняли '+cost.meanGridMs.toFixed(1)+' мс.';
 else if(cost.meanGridMs!=null) $('#timing').textContent+=' Из времени на фрагменты '+cost.meanGridMs.toFixed(1)+' мс занимает дополнительный проход.';
 const box=$('#frames');box.replaceChildren();
 for(const x of rows){
  btn(box,'Кадр '+x.i,()=>{
   $('img').src=$('#zoom').href=k+'-'+x.i+'.jpg';
   $('#scores').textContent='Показано поз — '+x.before+' → '+x.after+
    (x.tiles?.reference?' · Суставов в допуске — '+x.baseline.correct+' → '+x.tiles.correct+' из '+x.tiles.reference:
     x.reference?' · Совпало с разметкой — '+x.baseline_matches+' → '+x.tile_matches+' из '+x.reference+' · Без пары — '+(x.after-x.tile_matches):
     x.reference===0?' · Ложных поз — '+x.after:' · Суставы неразличимы');
   if(x.reference && x.matched_boxes){
    const hits=x.matched_boxes, prior=x.prior_boxes;
    const missed=Array.from({length:x.reference},(_,j)=>j).filter(j=>!hits.includes(j));
    const list=ids=>ids.map(j=>j+1).join(', ')||'нет';
    $('#scores').textContent+=' · Пропущенные рамки разметки по порядку в файле — '+list(missed);
    if(prior) $('#scores').textContent+=' · Добавлены вторым проходом — '+list(hits.filter(j=>!prior.includes(j)))+' · Потеряны — '+list(prior.filter(j=>!hits.includes(j)));
   }
  });
  const result=document.createElement('small');
  if(x.reference>=2){
   result.textContent='Найдено '+x.tile_matches+' / '+x.reference;
   if(x.tile_matches===x.reference)result.className='complete';
  }else{
   result.className='detail';
   result.textContent=x.reference===0?'Контроль':x.tiles?.reference?'Суставы':'Нет точек';
  }
  box.lastElementChild.append(result);
 }
 const firstMiss=rows.findIndex(x=>x.reference>=2&&x.tile_matches<x.reference);
 box.children[Math.max(0,firstMiss)].click();
});$('nav button').click()
</script></html>
