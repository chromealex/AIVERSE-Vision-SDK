const get = id=>document.getElementById(id);
let timer;
const time = m=>String(9+Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0');
const initial=counts.slice();
function useSeries(data, label){
  stopClock();
  counts.splice(0,4,...data);
  get('minute').max=data[0].length-1;
  get('minute').value=7;
  get('end').textContent=time(data[0].length-1);
  get('origin').textContent=label;
  get('source3d').textContent=label;
  get('csvStatus').textContent=label+' · '+data[0].length+' minutes loaded';
  render();
}
get('sampleCounts').onclick=()=>useSeries(parseAisleCounts(/*samplecsv*/),'Simulation SDK · synthetic');
get('defaultCounts').onclick=()=>useSeries(initial,'Synthetic minute counts');
get('csv').onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  try {
    if(file.size>32768) throw Error('Maximum CSV size: 32 KiB.');
    useSeries(parseAisleCounts(await file.text()),'Imported CSV');
  } catch(err){get('csvStatus').textContent='Import failed: '+err.message}
  e.target.value='';
};
const robot = '<svg aria-hidden="true" viewBox="0 0 48 40"><path fill="#060f18" d="M2 9h44v23H2z"/><rect x="5" y="3" width="38" height="34" rx="8" fill="currentColor"/><rect x="9" y="7" width="30" height="21" rx="4" fill="#24394d"/><path d="M15 12h18v12H15z" fill="#cfaa78"/><path d="M24 12v12" stroke="#fce2b8" stroke-width="3"/><path stroke="#17334b" stroke-width="3" d="M15 32h18"/></svg>';
function render() {
  const minute = Number(get('minute').value);
  const rows = counts.map(c=>snapshot(c, minute));

  get('clock').textContent = time(minute);
  get('lanes').querySelectorAll('.data').forEach(el=>el.remove());
  rows.forEach(({current,future,prior},i)=>{
    const lane = document.createElement('div');
    lane.className = 'lane data';
    const slots = Array.from({length:10},(_,j)=>'<div class="slot">'+(j<current?robot:'')+'</div>').join('');
    lane.innerHTML = '<b>'+('ABCD'[i])+'</b><div class="track '+(current>=8?'busy':'')+'">'+slots+'</div><b>'+current*10+'%</b><strong class="'+(future>=8?'hot':'')+'">'+future*10+'%</strong><span>'+prior*10+'%</span>';
    get('lanes').append(lane);
  });
  const hot = rows.flatMap((r,i)=>r.future>=8?['ABCD'[i]]:[]);
  get('notice').textContent = time(minute+2)+' forecast · '+(hot.length?'At least 80% occupied: '+hot.join(', '):'All aisles below 80%');
  get('total').textContent = rows.reduce((v,r)=>v+r.current,0)+' / 40 spaces occupied';
  const error = rows.reduce((v,r)=>v+Math.abs(r.current-r.prior),0)/4;
  get('error').textContent = 'Error this minute: '+error.toFixed(2)+' spaces per aisle';
  const result = backtest(counts, minute);
  const verdict = result.trend === result.unchanged ? 'Both methods tied.' :
    result.trend < result.unchanged ? 'The trend was closer.' : 'The last count was closer.';
  get('comparison').textContent = result.n+' completed aisle forecasts through '+time(minute)+
    '. Average error: '+result.trend.toFixed(2)+' spaces with the trend, '+
    result.unchanged.toFixed(2)+' using the last count. '+verdict;
  get('trendMae').textContent = result.trend.toFixed(2);
  get('lastMae').textContent = result.unchanged.toFixed(2);
  get('errorsByAisle').replaceChildren(...result.perAisle.map((score,i)=>{
    const row = document.createElement('tr');
    row.innerHTML = '<th scope="row">'+'ABCD'[i]+'</th><td>'+score.trend.toFixed(2)+
      '</td><td>'+score.unchanged.toFixed(2)+'</td>';
    return row;
  }));
  get('next').disabled = minute===Number(get('minute').max);
  if (minute===Number(get('minute').max)) stopClock();
}
function stopClock(){ clearInterval(timer); timer=null; get('play').textContent='Play'; }
function advance(){ get('minute').stepUp(); render(); }
get('play').onclick = ()=>{
  if(timer) return stopClock();
  if(get('next').disabled) { get('minute').value=5; render(); }
  timer=setInterval(advance,1000);
  get('play').textContent='Pause';
};
get('next').onclick=()=>{stopClock();advance()};
get('reset').onclick=()=>{stopClock();get('minute').value=7;render()};
get('minute').oninput=()=>{stopClock();render()};
get('switch').onclick=()=>{
  stopClock();
  const desk=get('desk');
  const open=desk.hidden;
  get('demo').hidden=open;get('space').hidden=open;
  desk.hidden=!open;
  get('switch').textContent=open?'Warehouse':'Media desk';
  desk.srcdoc=open?/*media*/:'';
};
render();
