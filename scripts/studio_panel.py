"""Pack the offline SDK pages in an independent Studio extension."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import sys

WAREHOUSE = """
<style>
main{width:96%;margin:12px auto}main>header,#closeTour{display:none!important}
#demo[data-tool]>*{display:none!important}
#demo[data-tool=parcels]>details:first-child,#demo[data-tool=datasets]>#ds{display:block!important;margin:0}
#demo>details:first-child>summary,#ds>summary{display:none}
#demo:not([data-tool])>details:first-child,#demo:not([data-tool])>#ds{display:none}
#parcelLab{margin-top:0}
</style>
<script>
addEventListener('message',e=>{
 if(e.source!==parent)return;
 const tool=e.data;
 if(!['warehouse','parcels','datasets','forecast','layout','pause'].includes(tool))return;
 const el=id=>document.getElementById(id);
 if(tool!=='warehouse')delete el('tour3').dataset.pending;
 if(tool!=='parcels')el('beltVideo').pause();
 if(tool!=='layout')el('clip').pause();
 if(tool!=='forecast')stopClock();
 if(!el('physical').hidden)el('closeTour').click();
 if(tool==='pause')return;
 if((tool==='layout')===el('spaceTab').hidden)el('space').click();
 const demo=el('demo'),parcels=demo.querySelector('details');
 if(tool==='datasets'||tool==='parcels')demo.dataset.tool=tool;
 else delete demo.dataset.tool;
 parcels.open=tool==='parcels';
 el('ds').open=tool==='datasets';
 if(tool==='warehouse')el('tour3').click();
 scrollTo(0,0);
});
</script>
"""
CAMERAS = """
<script>
addEventListener('message',e=>{
 const button=document.getElementById('play');
 if(e.source===parent&&e.data==='pause'&&['Пауза','Pause'].includes(button.textContent))button.click();
});
</script>
"""
SHELL = """<!doctype html><meta charset="utf-8"><title>Vision SDK</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#111720;color:#e5eaf2;font:14px system-ui;display:grid;grid-template-columns:196px minmax(0,1fr);height:100vh}
nav{display:flex;flex-direction:column;gap:6px;padding:12px 9px;border-right:1px solid #303a47}
header{display:flex;align-items:center;gap:9px;padding:5px 8px 17px;font-size:16px;font-weight:650}
header svg{width:26px;height:26px}button{font:inherit;background:transparent;border:0;border-radius:6px;text-align:left;color:#b7c6db;cursor:pointer;padding:11px 10px}
summary{cursor:pointer;color:#afbdd2;padding:12px 9px}details{border-top:1px solid #344050;margin-top:8px}details button{display:block;width:100%}
@media(max-width:850px){details{margin:0;border:0}details[open]{display:flex}details[open] button{width:auto;display:inline-block}}
button:hover{background:#1b2737}button[aria-pressed=true]{color:white;background:#225985}
main{display:grid;grid-template-rows:auto minmax(0,1fr);min-height:0}section{padding:12px 18px;background:#1a222f}p{font-size:13px;margin:6px 0 0;color:#b6c8dc;line-height:1.55;max-width:96ch}iframe{border:0;width:100%;height:100%;display:block}iframe[hidden],#status[hidden]{display:none}
@media(max-width:850px){body{grid-template-columns:100%;grid-template-rows:auto minmax(0,1fr)}nav{flex-direction:row;overflow-x:auto;white-space:nowrap;padding:5px}header{padding:4px}section{padding:8px 12px;max-height:105px;overflow:auto}}
</style>
<script id="i18n">__I18N__</script>
<nav aria-label="Инструменты"><header>__LOGO__Vision SDK</header></nav>
<main><section aria-live="polite"><strong></strong><p></p></section><div id="status" role="status">Vision SDK…</div></main>
<script>
const tools=[
  [
    "models",
    "Модели",
    "Состав установленного пакета и отдельные модели, использованные в примерах. Внешние веса не загружаются автоматически."
  ],
  [
    "media",
    "Видео и метрики",
    "Загрузите одно или два локальных видео. Сравните записи, проверьте синхронизацию, частоту кадров, пропуски и буфер воспроизведения."
  ],
  [
    "cameras",
    "Сведение камер",
    "Начните с одной записи и добавляйте другие камеры по мере необходимости. Загрузите детекции JSON, укажите четыре общие точки и сдвиг времени. В демо показаны синтетические данные."
  ],
  [
    "datasets",
    "Датасеты",
    "Добавьте фотографии или папку, создайте категории и обведите объекты. Сохраните разметку в JSON. Дообучение модели выполняется отдельно."
  ],
  [
    "parcels",
    "Посылки",
    "Откройте видео конвейера и выберите линию подсчёта. Номера и контуры помогают проверить проходы. При перекрытиях возможны пропуски. Для покадрового просмотра подключите готовый анализ JSON."
  ],
  [
    "poses",
    "Позы людей",
    "Покадровый просмотр готовых скелетов и выносок. Обработка выполняется отдельно, видео остаётся на устройстве."
  ],
  [
    "forecast",
    "Загрузка проходов",
    "Импортируйте поминутные значения из CSV по четырём проходам. Сравните прогноз на две минуты с фактической загрузкой и оцените ошибку."
  ],
  [
    "layout",
    "План склада",
    "Остановите видео на кадре с видом сверху. Нарисуйте стеллажи и проходы, затем проверьте схему в объёме. Высота условная."
  ],
  [
    "warehouse",
    "Склад в 3D",
    "Осмотрите демонстрационный склад с разных ракурсов. Переключайте крышу и освещение. Сцена иллюстративная и не зависит от загруженного видео."
  ]
];
function select(key){
 const [,title,hint]=tools.find(t=>t[0]===key);
 document.querySelector('strong').textContent=title;
 document.querySelector('p').textContent=hint;
 for(const b of document.querySelectorAll('nav button'))b.setAttribute('aria-pressed',String(b.id===key));
 current=key;show();
}
const examples=document.createElement('details');
examples.innerHTML='<summary>Примеры</summary>';
for(const [id,title] of tools){
 const b=document.createElement('button');b.textContent=title;b.id=id;b.onclick=()=>select(id);( ['models','media','cameras','datasets','poses'].includes(id)?document.querySelector('nav'):examples ).append(b);
}
document.querySelector('nav').append(examples);
const assets=__ASSETS__,views=new Map();
let current='cameras';
function show(){
 const key=['models','cameras','media','poses'].includes(current)?current:'warehouse';
 for(const [id,frame] of views){
  frame.hidden=id!==key;
  frame.contentWindow.postMessage(frame.hidden?'pause':current,'*');
 }
 if(views.has(key))return;
 const frame=document.createElement('iframe');
 frame.title=key;
 frame.sandbox='allow-scripts allow-downloads';
 views.set(key,frame);
 document.querySelector('main').append(frame);
 const bytes=Uint8Array.from(atob(assets[key]),c=>c.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
 new Response(stream).text().then(html=>{
  frame.onload=()=>{document.getElementById('status').hidden=true;show()};
  frame.srcdoc=html.replace(/^(\\s*<!doctype[^>]*>)?/i,m=>m+'<script>'+document.getElementById('i18n').textContent+'<\\/script>');
 }).catch(()=>{document.getElementById('status').textContent='Vision SDK could not unpack the workspace.'});
}
addEventListener('aiverse:locale',e=>{for(const frame of views.values())frame.contentWindow?.postMessage({type:'aiverse:locale',locale:e.detail},'*')});
addEventListener('message',e=>{
 if(e.data?.type!=='aiverse:get-locale')return;
 for(const frame of views.values())if(e.source===frame.contentWindow)e.source.postMessage({type:'aiverse:locale',locale:visionLocale.get()},'*');
});
if(typeof DecompressionStream==='function')select(current);
else document.getElementById('status').textContent='Vision SDK requires a WebView with gzip support.';
</script>"""


def build(root):
    pages = {}
    for key, name, adapter in [('warehouse', 'warehouse.html', WAREHOUSE),
                               ('cameras', 'Multi-Camera-Desk.html', CAMERAS)]:
        text = (root / name).read_text(encoding='utf-8')
        if len(text.encode()) > 1024**2:
            raise ValueError('Panel exceeds 1 MiB')
        pos = text.rindex('</html>')
        page = (text[:pos] + adapter + text[pos:]).encode()
        pages[key] = base64.b64encode(gzip.compress(page, mtime=0)).decode()
    media = (root / 'index.html').read_text(encoding='utf-8')
    media = media.replace('<link rel="stylesheet" href="style.css">',
                          '<style>' + (root / 'style.css').read_text(encoding='utf-8') +
                          'header,.camera,.record,form,main>p:first-of-type{display:none!important}</style>')
    for js in ('media.js', 'desk.js'):
        media = media.replace(f'<script defer src="{js}"></script>', '')
        media = media.replace('</body>', '<script>' + (root / js).read_text(encoding='utf-8') + '</script></body>')
    media = media.replace('</body>', """<script>
addEventListener('message',e=>{if(e.source===parent&&e.data==='pause')pauseBoth()})
</script></body>""")
    pages['media'] = base64.b64encode(gzip.compress(media.encode(), mtime=0)).decode()
    poses = (root / 'studio' / 'poses.html').read_text(encoding='utf-8').encode()
    pages['poses'] = base64.b64encode(gzip.compress(poses, mtime=0)).decode()
    inventory = (root / 'studio' / 'models.html').read_text(encoding='utf-8').encode()
    pages['models'] = base64.b64encode(gzip.compress(inventory, mtime=0)).decode()
    logo = (root / 'docs/brand/icon-on-dark.svg').read_text(encoding='utf-8')
    i18n = (root / 'studio' / 'i18n.js').read_text(encoding='utf-8').replace('</script', '<\\/script')
    data = SHELL.replace('__I18N__', i18n).replace('__LOGO__', logo).replace('__ASSETS__', json.dumps(pages, separators=(',', ':'))).encode()
    if len(data) > 1024**2:
        raise ValueError('Studio bundle exceeds 1 MiB')
    return data


if __name__ == '__main__':
    data = build(Path(__file__).resolve().parents[1])
    Path(sys.argv[1]).write_bytes(data)
    print(hashlib.sha256(data).hexdigest())
