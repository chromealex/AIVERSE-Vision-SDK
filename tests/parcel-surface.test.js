const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=['cluster-boxes','dense-parcels'].map(n=>fs.readFileSync(
  path.join(__dirname,'../warehouse/'+n+'.js'),'utf8')).join('\n');
const {regions,add}=new Function(src+';return {regions:parcelSurfaceRegions,add:addSurfaceParcels}')();

function frame(c,rects){
  const pixels=new Uint8Array(304*304*c);
  for(let y=0;y<304;y++)for(let x=0;x<304;x++){
    const r=rects.find(b=>x>=b.x&&x<b.x+b.w&&y>=b.y&&y<b.y+b.h);
    const k=(y*304+x)*c;
    pixels.fill(r?r.value:100+(y>>3),k,k+3);
    if(c===4)pixels[k+3]=(x+y)%256;
  }
  return pixels;
}
const a={x:24,y:32,w:48,h:56,value:15},b={x:212,y:216,w:56,h:64,value:237};
const candidate={x:24,y:32,w:48,h:56,score:.3};

test('Surface scan separates light and dark cartons on a gradient and ignores alpha',()=>{
  const rgb=regions(frame(3,[a,b]),3);
  assert.deepEqual(rgb,regions(frame(4,[a,b]),4));
  assert.deepEqual(rgb.map(({x,y,w,h})=>[x,y,w,h]),[[24,32,48,56],[212,216,56,64]]);
  assert.deepEqual(regions(frame(3,[]),3),[]);
});

test('Reject weak contrast, clipped outlines and frames dominated by saturation',()=>{
  assert.deepEqual(regions(frame(3,[{...a,value:80}]),3),[]);
  assert.deepEqual(regions(frame(3,[{...a,x:0}]),3),[]);
  assert.deepEqual(regions(frame(3,[a,{x:0,y:180,w:304,h:124,value:255}]),3),[]);
});

test('Surface regions require detector support and keep primary boxes in order',()=>{
  const regions=[a,b];
  assert.deepEqual(add([],regions,[],[]),[]);
  assert.deepEqual(add([],regions,[{...candidate,score:-1.3}],[]),[]);
  assert.deepEqual(add([],regions,[],[candidate]),[candidate]);
  assert.deepEqual(add([b],regions,[candidate],[]),[b,candidate]);
  assert.deepEqual(add([candidate],regions,[candidate],[]),[candidate]);
});

test('Reject a merged outline spanning competing parcel centres',()=>{
  const merged={x:24,y:32,w:84,h:56};
  const neighbour={...candidate,x:76};
  assert.deepEqual(add([],[merged],[candidate],[neighbour]),[]);
  assert.deepEqual(add([],[{...merged,w:110}],[candidate],[]),[]);
});
