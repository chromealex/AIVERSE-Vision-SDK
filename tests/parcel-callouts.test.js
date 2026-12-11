const test=require('node:test');
const assert=require('node:assert/strict');
const {cartonFaces,placeParcelLabels}=require('../warehouse/parcel-callouts.js');
test('A carton requires a rim and a supported silhouette, with no clipping',()=>{
 const W=100,H=64,b={x:10,y:12,w:70,h:36},rgb=new Uint8Array(W*H*3);
 const fill=(fold,mirror=false)=>{
  rgb.fill(0);
  for(let u=0;u<60;u++){
   const top=4+Math.max((18-u)*.33,(u-18)*.14);
   const lid=4+Math.min(6+u*.14,6+(60-u)*.33);
   const base=32-Math.max((42-u)*.14,(u-42)*.33);
   for(let j=Math.ceil(top);j<base;j++)
    rgb.set(fold&&j<lid?[196,170,152]:[134,108,90],3*((b.y+j)*W+b.x+5+(mirror?59-u:u)));
  }
 };
 fill(false);assert.equal(cartonFaces(rgb,W,H,b,3),null);
 for(const mirror of [false,true]){
  fill(true,mirror);
  const corners=cartonFaces(rgb,W,H,b,3);
  assert.equal(corners.length,8);
  for(const [x,y] of corners)assert.ok(x>=b.x&&x<=b.x+b.w&&y>=b.y&&y<=b.y+b.h);
  assert.equal(cartonFaces(rgb,W,H,{...b,x:0},3),null);
 }
});
test('Nearby parcels get separate labels inside the canvas',()=>{
 for(const top of [1,170,380,660]){
  const items=[5,450,460,470,510,1200].map((x,i)=>({x,y:top+i*4,w:100,h:70,cx:x+50,width:190}));
  const labels=placeParcelLabels(items,1350,760);
  assert.equal(labels.length,items.length);
  for(const a of labels){
   assert.ok(a.x>=0&&a.x+a.width<=1350&&a.y>=0&&a.y+46<=760);
   for(const b of labels)if(a!==b)assert.ok(a.x+a.width<=b.x||b.x+b.width<=a.x||Math.abs(a.y-b.y)>=46);
  }
 }
});
test('The callout dot sits on the projected lid when its box is offset',()=>{
 const src=require('node:fs').readFileSync(require('node:path').join(__dirname,'../warehouse/parcel-callouts.js'),'utf8');
 const draw=new Function('module',src+';return drawParcelCallouts')(undefined);
 const dots=[];
 const ctx=new Proxy({canvas:{width:1350,height:760},measureText:()=>({width:42}),arc:(x,y)=>dots.push([x,y])},{
   get:(target,key)=>target[key]??(()=>{})
 });
 const item={x:180,y:200,w:160,h:100,color:'#82caff',id:1,text:'Слева',
   faces:[[190,230],[190,260],[285,240],[285,270],[310,220],[310,250],[215,210],[215,240]]};
 draw(ctx,[item]);
 assert.deepEqual(dots,[[250,225]]);
 draw(ctx,[{...item,volume:false}],false);
 assert.equal(dots.length,1);
});
const {parcelOverlay}=require('../warehouse/parcel-callouts.js');
const display=(o,boxes,ms)=>o.frame(boxes,ms,960,['L','C','R'],['blue','gold','green']);
const parcel=(id,x,y=200)=>({id,x,y,w:100,h:80,contour:{id,x}});
function slots(items){
  for(const b of items){b.cx=b.x+b.w/2;b.width=200}
  return new Map(placeParcelLabels(items,960,720).map(l=>[l.item.id,[l.x,l.y]]));
}
test('Display anchors survive crowding, changed order and zone flicker without modifying input',()=>{
  const o=parcelOverlay(),a=parcel(1,269),b=parcel(2,450);
  const old=slots(display(o,[a,b],0));
  const raw=parcel(1,272),row=display(o,[b,raw,parcel(3,255)],33);
  const next=slots(row);
  assert.deepEqual(next.get(1),old.get(1));assert.deepEqual(next.get(2),old.get(2));
  assert.equal(row[1].text,'L');assert.equal(row[1].x,269);
  assert.equal(row[1].contour,a.contour);assert.equal(raw.x,272);
  assert.equal(display(o,[parcel(1,315)],66)[0].x,315);
  assert.equal(display(o,[parcel(1,315)],99)[0].text,'C');
});
test('Imported mask contours follow the current frame at a stationary box',()=>{
  const overlay=parcelOverlay();
  const first={...parcel(1,269),exactMask:true};
  const next={...parcel(1,269),exactMask:true};
  display(overlay,[first],0);
  assert.equal(display(overlay,[next],33)[0].contour,next.contour);
});
test('No ghost parcels, stale slots or motion trails after seek and reset',()=>{
  const o=parcelOverlay();
  slots(display(o,[parcel(4,240)],100));
  assert.deepEqual(display(o,[],133),[]);
  assert.ok(display(o,[parcel(4,240)],166)[0].display.slot);
  assert.equal(display(o,[parcel(4,240)],50)[0].display.slot,undefined);
  slots(display(o,[parcel(4,240)],60));
  assert.equal(display(o,[parcel(4,240)],550)[0].display.slot,undefined);
  slots(display(o,[parcel(4,240)],600));o.reset();
  assert.equal(display(o,[parcel(4,242)],605)[0].x,242);
});
test('One-frame depth fits never flash and a missing fit does not drop a stable lid',()=>{
  const o=parcelOverlay(),a=parcel(1,210),faces=Array.from({length:8},(_,i)=>[220+i,230+i]);
  const fit=ms=>display(o,[{...a,faces}],ms)[0].faces;
  assert.equal(fit(0),null);assert.equal(fit(0),null);assert.equal(fit(33),null);
  assert.deepEqual(fit(66),faces);
  assert.deepEqual(display(o,[a],99)[0].faces,faces);
});
test('A returning parcel cannot displace a continuously visible label',()=>{
  const o=parcelOverlay(),a=parcel(1,240),b=parcel(2,240);
  slots(display(o,[a],0));
  const before=slots(display(o,[b],33));
  const after=slots(display(o,[a,b],66));
  assert.deepEqual(after.get(2),before.get(2));
  assert.notDeepEqual(after.get(1),after.get(2));
});
test('A nearby label follows slow motion without drifting toward the screen edge',()=>{
  const o=parcelOverlay();
  for(let i=0;i<80;i++){
    const [x,y]=slots(display(o,[parcel(1,180+3*i,300+i)],33*i)).get(1);
    assert.ok(Math.abs((x+100)-(230+3*i))<15);
    assert.ok(y+46<300+i&&300+i-y<100);
  }
});

test('A neighbouring carton approaching the label makes it slide on the same side',()=>{
  const item={x:700,y:300,w:100,h:80,cx:750,width:200,
    display:{continuous:true,slot:{x:650,y:224,cx:750,cy:340,below:false}}};
  const neighbour={x:500,y:200,w:100,h:80,cx:550,width:200};
  let y=224;
  for(let i=0;i<10;i++){
    const [label,other]=placeParcelLabels([neighbour,item],960,720);
    assert.equal(label.item,item);
    assert.equal(label.below,false);
    assert.ok(label.y<=y&&y-label.y<=14);
    assert.ok(label.x>=other.x+other.width||Math.abs(label.y-other.y)>=46);
    y=label.y;
  }
  assert.ok(y+46<neighbour.y);
});
