"""Build a self-contained side-by-side review of two parcel mask audits."""
import argparse
import base64
import json
from pathlib import Path
import zipfile


def compare(before, after):
    if len(before) != len(after) or not after:
        raise ValueError('Audits must cover the same nonempty split')
    for a, b in zip(before, after):
        if a['image'] != b['image'] or a['expected'] != b['expected']:
            raise ValueError('Different source or label count')
        for row in (a, b):
            d = row['detected']
            if (len(d) != row['expected'] or not all(type(v) is bool for v in d)
                    or sum(d) != sum(x >= .5 for x in row['mask'])):
                raise ValueError('Inconsistent per-instance matches')
        b['lost'] = sum(x and not y for x,y in zip(a['detected'], b['detected']))
        b['gain'] = sum(y and not x for x,y in zip(a['detected'], b['detected']))
        b['added'] = [i for i,(x,y) in enumerate(zip(a['detected'], b['detected'])) if y and not x]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive','split','before','after','output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--multi-size', action='store_true', help='Label the three-scale review')
    args = parser.parse_args()
    frames = json.loads(args.after.read_text())['frames']
    compare(json.loads(args.before.read_text())['frames'], frames)
    polygons = json.loads((args.split/'polygons.json').read_text())
    names = json.loads((args.split/'names.json').read_text())
    if names != [r['image'] for r in frames] or len(polygons) != len(frames):
        raise ValueError('Incorrect split order')
    sorting = names[0].startswith('file-004.mp4#')
    if sorting:
        clips = json.loads(Path(__file__).with_name('sorting-groups.json' if len(names)==6 else 'sorting-replay.json' if len(names)==8 else 'sorting-polygons.json').read_text())['clips']
        if (names != [f"{c['file']}#{i}" for c in clips for i in c['frames']]
                or polygons != [row for c in clips for row in c['frames'].values()]):
            raise ValueError('Different sorting frames or outlines')
    real = names[0].startswith('parcel2d_real/')
    if real or sorting:
        from io import BytesIO
        from PIL import Image
    source = args.archive.open('rb') if sorting else zipfile.ZipFile(args.archive)
    with source as archive:
        for f, g in zip(frames, polygons):
            if len(g) != f['expected']:
                raise ValueError('Polygon count mismatch')
            f['gt'] = g
            if sorting:
                image = Image.frombytes('RGB', (304, 304), archive.read(304*304*3))
                resized = BytesIO()
                image.save(resized, 'JPEG', quality=95)
                raw = resized.getvalue()
                f['title'] = f['image']
            else:
                raw = archive.read(f['image'])
            if real:
                image = Image.open(BytesIO(raw)).convert('RGB')
                resized = BytesIO()
                image.resize((608,608), Image.Resampling.LANCZOS).save(resized, 'JPEG', quality=89)
                raw = resized.getvalue()
                f['title'] = Path(f['image']).parent.name
            f['jpg'] = base64.b64encode(raw).decode('ascii')
        if sorting and archive.read(1):
            raise ValueError('Unexpected trailing frame data')
    gained, lost = (sum(r[key] for r in frames) for key in ('gain','lost'))
    print('Gained', gained, 'lost', lost)
    js = (Path(__file__).resolve().parents[2]/'warehouse/parcel-callouts.js').read_text()
    data = json.dumps(frames, separators=(',',':')).replace('<',r'\u003c')
    page = HTML.replace('CALLOUTS', js).replace('DATASET', data)
    page = page.replace('STATS', f"{len(frames)} кадров　·　+{gained} / −{lost}")
    if real:
        page = page.replace('DINOv2 · соседние посылки　/　PACKAGE-SEG',
                            'DINOv2　/　PARCEL2D REAL · '+names[0].split('/')[1].upper())
        start = page.index('<small>Изображения и разметка')
        end = page.index('</small>', start)
        page = (page[:start]+'<small>Изображения и разметка — '
                '<a href="https://doi.org/10.5281/zenodo.8031971">Naumann, Hertlein, Zhou, Dörr, Furmans · Parcel2D Real</a> · '
                '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. '
                'Кадры масштабированы, добавлены контуры и подписи.'+page[end:])
    if sorting:
        page = page.replace('DINOv2 · соседние посылки　/　PACKAGE-SEG',
                            'DINOv2　/　СОРТИРОВКА · 004 + 005')
        start = page.index('<small>Изображения и разметка')
        end = page.index('</small>', start)
        page = (page[:start]+'<small>Кадры — <a href="https://huggingface.co/datasets/'
                'puheliang/dual_arm_collaborative_express_parcel_sorting_20260525_all_merged">'
                'puheliang</a> · Apache 2.0. Добавлена приблизительная разметка видимых контуров. '
                'Две записи с одной установки. Красным отмечены пропуски.'+page[end:])
    if args.multi_size:
        page = page.replace('DINOv2　/　СОРТИРОВКА', 'Три масштаба　/　СОРТИРОВКА')
        page = page.replace('DINOv2 · соседние посылки', 'Три масштаба').replace('DINOv2　/　PARCEL2D', 'Три масштаба　/　PARCEL2D')
    args.output.write_text(page, encoding='utf-8')


HTML = """<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vision SDK · Маски посылок</title>
<style>
*{box-sizing:border-box}body{max-width:1230px;margin:auto;padding:22px;background:#0b141e;color:#edf5ff;font:15px system-ui}header,nav,footer,.line{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header,.line{justify-content:space-between}small,a{color:#8cb9d1}h1{font-size:clamp(22px,3vw,34px);margin:7px 0}nav{margin:18px 0}button,select{background:#183044;color:white;border:1px solid #335569;padding:8px 12px;border-radius:8px;font:inherit;cursor:pointer}button:hover{background:#27556c}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}article{background:#132231;border-radius:12px;padding:14px}canvas{width:100%;display:block;border-radius:6px}b{font-size:17px}.line{margin:0 0 12px}footer{margin:15px 0;font-size:14px}input{accent-color:#58d4c2}#range{flex:1;min-width:100px}#image{overflow-wrap:anywhere} @media(max-width:680px){main{grid-template-columns:1fr}body{padding:10px}}</style>
<header><div><small>AIVERSE　/　VISION SDK · DINOv2 · соседние посылки　/　PACKAGE-SEG</small><h1>Маски посылок</h1></div><div>STATS</div></header>
<nav><select id="filter" aria-label="Группа кадров"><option value="all">Все кадры</option><option value="several">Несколько масок</option><option value="volume">С 3D-гранями</option><option value="error">Неточное совпадение</option><option value="miss">Есть пропуски</option><option value="empty">Нет обнаружений</option><option value="gain">Новые совпадения</option><option value="lost">Потерянные совпадения</option></select><button id="prev" aria-label="Назад">←</button><span id="position"></span><button id="next" aria-label="Вперёд">→</button><input id="range" type="range" min="0" value="0" aria-label="Кадр"><label><input id="volume" type="checkbox"> Грани 3D</label><label><input id="labels" type="checkbox" checked> Выноски</label></nav>
<main><article><div class="line"><b>Разметка</b><span id="aLabel"></span></div><canvas width="912" height="912" id="a"></canvas></article><article><div class="line"><b>Vision SDK</b><span id="bLabel"></span></div><canvas width="912" height="912" id="b"></canvas></article></main>
<footer>Слева бирюзовым отмечены новые совпадения. Справа цвет показывает положение в кадре. В выноске показано совпадение маски с эталоном по IoU. Номер действует в пределах кадра.<small id="image"></small></footer>
<small>Изображения и разметка — <a href="https://universe.roboflow.com/factorypackage/factory_package">factorypackage, 2024</a> / <a href="https://docs.ultralytics.com/datasets/segment/package-seg/">Ultralytics Package-Seg</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Кадры показаны в пропорциях входа модели.</small>
<script>
CALLOUTS
const data=DATASET,$=id=>document.getElementById(id);
let subset=data,n=0;
function draw(){
 const row=subset[n],pic=new Image();
 $('position').textContent=(n+1)+' / '+subset.length;$('range').max=subset.length-1;$('range').value=n;
 $('image').textContent='К исходному расчёту　+'+row.gain+'　−'+row.lost+'　·　'+(row.title||row.image.split('/').pop());
 pic.onload=()=>{
 if(subset[n]!==row)return;
 const a=$('a').getContext('2d'),b=$('b').getContext('2d');
 for(const ctx of [a,b])ctx.drawImage(pic,0,0,912,912);
 $('aLabel').textContent='Посылок '+row.gt.length;
 $('bLabel').textContent='Масок '+row.mask.length+' · IoU ≥ 0,5 у '+row.mask.filter(s=>s>=.5).length;
 for(const [id,p] of row.gt.entries()){
 a.beginPath();for(let j=0;j<p.length;j+=2)a.lineTo(3*p[j],3*p[j+1]);a.closePath();
 a.strokeStyle='#061522';a.lineWidth=4;a.stroke();a.strokeStyle=!row.detected[id]?'#ff637c':row.added.includes(id)?'#56efd0':'#ffd76b';a.lineWidth=row.added.includes(id)?4:2;a.stroke()}
 const owner=new Uint16Array(304*304);
 const boxes=row.runs.map((r,j)=>{
 let x=304,y=304,right=0,bottom=0;
 for(let k=0;k<r.length;k+=2){
 const pos=r[k],len=r[k+1],col=pos%304,t=Math.floor(pos/304);
 owner.fill(j+1,pos,pos+len);x=Math.min(x,col);y=Math.min(y,t);right=Math.max(right,col+len);bottom=Math.max(bottom,t+1)}
 return {x:x*3,y:y*3,w:3*(right-x),h:3*(bottom-y)}});
 const paths=parcelContours(owner,304,304,boxes,0,0,3,3);
 drawParcelCallouts(b,boxes.map((box,i)=>({...box,id:i+1,contour:paths[i],segment:true,volume:$('volume').checked,
 faces:row.faces[i]?.map(([x,y])=>[3*x,3*y]),text:'IoU '+row.mask[i].toFixed(2),color:['#82caff','#ffd36b','#56efd0'][Math.min(2,Math.floor((box.x+box.w/2)/304))]})),$('labels').checked)
 };
 pic.src='data:image/jpeg;base64,'+row.jpg;
}
$('filter').onchange=()=>{
 const f=$('filter').value;
 subset=data.filter(r=>matches(r,f));
 n=0;draw()};
function matches(r,f){return f==='all'||((f==='lost'||f==='gain')&&r[f])||(f==='several'&&r.mask.length>=2)||(f==='volume'&&r.faces.some(Boolean))||(f==='error'&&r.mask.some(x=>x<.5))||(f==='miss'&&r.detected.includes(false))||(f==='empty'&&!r.mask.length)}
$('range').oninput=e=>{n=+e.target.value;draw()};
$('prev').onclick=()=>{n=(n+subset.length-1)%subset.length;draw()};
$('next').onclick=()=>{n=(n+1)%subset.length;draw()};
$('labels').onchange=$('volume').onchange=draw;
for(const opt of $('filter').options){
 opt.disabled=!data.some(r=>matches(r,opt.value));
}
if(data.some(r=>r.gain))$('filter').value='gain';
$('filter').onchange();
</script></html>"""


if __name__ == '__main__':
    main()
