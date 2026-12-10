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
