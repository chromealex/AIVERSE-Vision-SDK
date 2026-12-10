;(()=>{
const $=id=>document.getElementById('ds'+id), canvas=$('Canvas'), ctx=canvas.getContext('2d')
const classes=Array.from($('Mode').options,o=>o.value), splits=['train','val','test']
const palette=['#71e5cb','#ffd36b','#82caff','#ff9d87','#bb9cff','#ec88ad','#fcb54e','#a6ec7d','#79cee0']
const limit=32*1024*1024, format='aiverse.review.1'
let photos=[], index=0, draft=[], removed, active, busy=false
const current=()=>photos[index], tell=t=>$('Status').textContent=t
const name=k=>$('Mode').options[classes.indexOf(k)].text
const changed=()=>tell('Есть изменения. Сохраните набор в файл.')
function check(ok){if(!ok)throw Error('Проверьте формат, разметку и размер набора.')}
const custom=[]
const clean=s=>s.normalize('NFC').trim().replace(/\s+/g,' ')
function addClass(label){
 const id='user/'+label
 if(!classes.includes(id)){
  classes.push(id);custom.push(label);$('Mode').add(new Option(label,id))
 }
 return id
}
$('Add').onclick=()=>{
 const label=clean($('Category').value)
 if(!label||custom.length>=100||classes.some(k=>name(k).toLowerCase()===label.toLowerCase()))return tell('Введите уникальное название. До 100 своих категорий.')
 $('Mode').value=addClass(label);$('Category').value='';changed();update()
}
$('Category').onkeydown=e=>{if(e.key==='Enter')$('Add').click()}
function valid(points){
 if(!Array.isArray(points)||points.length<3||points.length>2048)return false
 if(!points.every(p=>Array.isArray(p)&&p.length===2&&p.every(x=>Number.isFinite(x)&&x>=0&&x<=1)))return false
 return Math.abs(points.reduce((sum,[x,y],i)=>{
  const [a,b]=points[(i+1)%points.length];return sum+x*b-y*a
 },0))>1e-8
}
function draw(){
 if(!active)return
 const w=canvas.width,h=canvas.height
 ctx.drawImage(active,0,0,w,h)
 const objects=current().objects, dense=objects.length>5&&objects.every(o=>o.kind===objects[0].kind)
 const tags=[]
 const outline=(kind,points,final,index)=>{
  if(!points.length)return
  const color=palette[classes.indexOf(kind)%palette.length], size=Math.max(1.5,w/(dense?570:425))
  ctx.strokeStyle=color;ctx.lineWidth=size;ctx.beginPath()
  for(const [x,y] of points)ctx.lineTo(x*w,y*h)
  if(final){ctx.closePath();ctx.fillStyle=color+'30';ctx.fill()}
  ctx.stroke()
  ctx.fillStyle=color
  if(!final)for(const [x,y] of points)ctx.fillRect(x*w-size,y*h-size,2*size,2*size)
  if(final){
   if(dense){
    const xs=points.map(p=>p[0]*w),ys=points.map(p=>p[1]*h)
    tags.push([index+1,(Math.min(...xs)+Math.max(...xs))/2,(Math.min(...ys)+Math.max(...ys))/2,color])
    return
   }
   ctx.font='bold '+size*5+'px system-ui'
   const text=name(kind), width=ctx.measureText(text).width+8
   const x=Math.max(0,Math.min(w-width,points[0][0]*w)),y=Math.max(size*6,points[0][1]*h)
   ctx.fillRect(x,y-size*6,width,size*6);ctx.fillStyle='#061725';ctx.fillText(text,x+4,y-size)
  }
 }
 objects.forEach((o,i)=>outline(o.kind,o.points,true,i))
 const used=[],r=Math.max(10,w/75)
 ctx.font='bold '+r+'px system-ui'
 for(const [id,cx,cy,color] of tags){
  const x=Math.max(r,Math.min(w-r,cx)),y=Math.max(r,Math.min(h-r,cy))
  if(used.some(([u,v])=>Math.hypot(x-u,y-v)<2*r+2))continue
  used.push([x,y])
  ctx.fillStyle='#061725';ctx.strokeStyle=color;ctx.lineWidth=r/9
  ctx.beginPath();ctx.arc(x,y,r-1,0,Math.PI*2);ctx.fill();ctx.stroke()
  ctx.fillStyle='white';ctx.fillText(id,x-ctx.measureText(id).width/2,y+r*.35)
 }
 outline($('Mode').value,draft,false)
}
const queues=[['Pending','На проверку',p=>!p.reviewed],['Blank','Без контуров',p=>!p.reviewed&&!p.objects.length],['Marked','Проверить контуры',p=>!p.reviewed&&p.objects.length]]
function update(){
 const r=current(), n=photos.filter(p=>p.reviewed).length
 $('Stats').textContent=n+' / '+photos.length+' проверено · '+photos.reduce((s,p)=>s+p.objects.length,0)+' объектов'
 $('Progress').max=photos.length||1;$('Progress').value=n
 $('Grid').hidden=!r;$('Restore').hidden=!removed
 const counts=new Map()
 for(const p of photos)for(const o of p.objects)counts.set(o.kind,(counts.get(o.kind)||0)+1)
 $('Legend').textContent=classes.filter(k=>counts.has(k)||custom.includes(name(k))).map(k=>name(k)+' '+(counts.get(k)||0)).join(' · ')
 const parcels=photos.filter(p=>p.reviewed&&p.objects.length&&p.objects.every(o=>o.kind==='parcel'))
 $('Training').textContent='Подтверждённые фото посылок · обучение '+parcels.filter(p=>p.split==='train').length+' · проверка '+parcels.filter(p=>p.split==='val').length
 const lock=busy||!!draft.length
 for(const [id,title,match] of queues){
  const n=photos.filter(match).length
  $(id).disabled=lock||!n;$(id).textContent=title+' · '+n
 }
 for(const key of ['Add','Folder','Photos','Open','Save','Next','Prev','Split','Remove','Restore','Empty','Mode'])$(key).disabled=lock
 $('Save').disabled=lock||!r;$('Done').disabled=busy||!valid(draft);$('Undo').disabled=busy||!r||(!draft.length&&!r.objects.length)
 if(!r){$('List').replaceChildren();return}
 $('Empty').textContent=r.reviewed?'Вернуть на проверку':r.objects.length?'Подтвердить кадр':'Подтвердить пустой'
 $('Split').value=r.split
 $('Hint').textContent=r.name+' · '+r.source+' · '+(draft.length?'Вершин '+draft.length+' · завершите контур или отмените шаг.':'Отметьте контур точками. Выборка назначается всей серии.')
 const list=$('List')
 if(list.children.length!==photos.length||list.firstChild?.record!==photos[0]){
  list.replaceChildren(...photos.map((p,i)=>{
   const b=document.createElement('button'),img=new Image()
   img.loading='lazy';img.src=p.image;b.record=p;b.append(img,document.createElement('span'));b.onclick=()=>select(i);return b
  }))
 }
 Array.from(list.children).forEach((b,i)=>{
  const p=photos[i];b.disabled=lock;b.setAttribute('aria-current',i===index)
  b.lastChild.textContent=(p.reviewed?'✓ ':p.objects.length?'Проверить контуры · ':'Без контуров · ')+p.name+' · '+p.split+' · '+p.objects.length
 })
 draw()
}
async function select(i){
 if(busy||draft.length)return
 index=i;active=null
 const r=current();update()
 if(!r)return
 const img=new Image();img.src=r.image
 ctx.clearRect(0,0,canvas.width,canvas.height)
 await img.decode()
 if(r!==current())return
 active=img
 const scale=Math.max(1,Math.min(1440/r.width,1800/r.height))
 canvas.width=Math.round(r.width*scale);canvas.height=Math.round(r.height*scale);draw()
 $('List').children[i].scrollIntoView({block:'nearest'})
}
async function decode(src){
 check(typeof src==='string'&&/^data:image\/(png|jpeg|webp);base64,/.test(src))
 const img=new Image();img.src=src;await img.decode()
 const width=img.naturalWidth,height=img.naturalHeight
 check(width*height<=16000000&&Math.max(width,height)<=8192)
 return {width,height}
}
async function add(files,opening){
 if(!files.length||busy||draft.length)return
 busy=true;update();tell('Проверяю изображения…')
 try{
  const fresh=[], known=new Set(photos.map(p=>p.image)), grouped=new Map(photos.map(p=>[p.source,p.split]))
  let incoming=[]
  let total=photos.reduce((n,p)=>n+p.image.length,0),skip=0
  if(opening){
   check(files[0].size<=48*1024*1024)
   const doc=JSON.parse(await files[0].text())
   check(doc.format===format&&Array.isArray(doc.photos));files=doc.photos
   incoming=doc.categories??[]
   check(Array.isArray(incoming)&&incoming.length<=100)
   const names=new Set(classes.map(k=>name(k).toLowerCase()))
   for(const label of incoming){
    check(typeof label==='string'&&label.length>0&&label.length<=40&&label===clean(label))
    if(!custom.includes(label)){
     check(!names.has(label.toLowerCase()));names.add(label.toLowerCase())
    }
   }
   check(new Set([...custom,...incoming]).size<=100)
  }
  const source='Фото '+Date.now()
  for(const item of files){
   let p
   if(opening){
    const {name,source,image,split,reviewed,objects}=item
    check(typeof name==='string'&&typeof source==='string'&&source&&source.length<=200&&name.length<=300&&splits.includes(split)&&typeof reviewed==='boolean'&&Array.isArray(objects))
    check(objects.every(o=>(classes.includes(o.kind)||incoming.some(c=>'user/'+c===o.kind))&&valid(o.points)))
    p={name,source,image,split,reviewed,objects:objects.map(({kind,points})=>({kind,points}))}
   }else{
    if(!['image/jpeg','image/webp','image/png'].includes(item.type)){skip++;continue}
    check(item.size<=limit)
    const image=await new Promise((ok,fail)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result);reader.onerror=fail;reader.readAsDataURL(item)})
    const series=item.webkitRelativePath?.split('/')[0]||source
    p={name:item.name,source:series,image,split:grouped.get(series)||'train',reviewed:false,objects:[]}
   }
   if(known.has(p.image)){skip++;continue}
   total+=p.image.length;check(total<=limit*4/3+20000&&photos.length+fresh.length<500)
   check(!grouped.has(p.source)||grouped.get(p.source)===p.split)
   grouped.set(p.source,p.split)
   try{Object.assign(p,await decode(p.image))}catch(e){if(opening)throw e;skip++;continue}
   known.add(p.image);fresh.push(p)
  }
  incoming.forEach(addClass)
  const start=photos.length
  if(fresh.length)removed=null
  photos.push(...fresh)
  busy=false
  if(fresh.length)await select(start)
  tell('Добавлено '+fresh.length+' · пропущено '+skip+' (повтор или формат).')
 }catch(e){tell('Не удалось добавить набор. Проверьте файлы, лимит и выборки серий.')}
 finally{busy=false;update()}
}
for(const id of ['Photos','Folder','Open'])$(id).onchange=e=>{
 const files=Array.from(e.target.files);e.target.value='';add(files,id==='Open')
}
canvas.onclick=e=>{
 if(!active||busy||draft.length>=2048)return
 const rect=canvas.getBoundingClientRect()
 draft.push([(e.clientX-rect.left)/rect.width,(e.clientY-rect.top)/rect.height]);update()
}
$('Done').onclick=()=>{
 const r=current();r.objects.push({kind:$('Mode').value,points:draft});r.reviewed=false;draft=[];changed();update()
}
$('Undo').onclick=()=>{
 if(draft.length)draft.pop()
 else {const r=current(),o=r.objects.pop();$('Mode').value=o.kind;draft=o.points;r.reviewed=false;changed()}
 update()
}
$('Empty').onclick=()=>{current().reviewed=!current().reviewed;changed();update()}
$('Remove').onclick=()=>{removed=photos.splice(index,1)[0];changed();select(Math.max(0,Math.min(index,photos.length-1)))}
$('Restore').onclick=()=>{
 if(photos.some(p=>p.image===removed.image))return tell('Фото уже в наборе.')
 removed.split=photos.find(p=>p.source===removed.source)?.split||removed.split
 photos.push(removed);removed=null;changed();select(photos.length-1)
}
$('Split').onchange=()=>{for(const p of photos)if(p.source===current().source)p.split=$('Split').value;changed();update()}
$('Prev').onclick=()=>select((index+photos.length-1)%photos.length)
$('Next').onclick=()=>select((index+1)%photos.length)
for(const [id,,match] of queues)$(id).onclick=()=>{
 for(let j=1;j<=photos.length;j++){const i=(index+j)%photos.length;if(match(photos[i]))return select(i)}
}
$('Save').onclick=()=>{
 const blob=new Blob([JSON.stringify({format,photos,categories:custom})],{type:'application/json'})
 if(blob.size>48*1024*1024)return tell('Файл больше 48 МиБ. Разделите набор.')
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='vision-review.json';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),30000);tell('Проверьте загрузку файла перед закрытием.')
}
update()
})()
