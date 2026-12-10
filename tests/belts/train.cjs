// Fit the offline parcel appearance model on annotated samples only, excluding review frames.
const {packagingSamples}=require('../../warehouse/parcels.js');
const fs=require('node:fs'),path=require('node:path');
let seed=741;
const random=()=>((seed=Math.imul(seed,1664525)+1015404223>>>0)/4294967296);
const samples=[],target=[];
function add(rgb,w,h,rects,step){
 const at=packagingSamples(rgb,w,h,3);
 for(let y=1;y<h;y++)for(let x=1;x<w;x++){
  const yes=rects.some(([l,t,a,b])=>x>=l&&x<l+a&&y>=t&&y<t+b);
  if(!yes&&random()>step)continue;
  if(!yes&&rects.some(([l,t,a,b])=>x>=l-3&&x<l+a+3&&y>=t-3&&y<t+b+3))continue;
  samples.push(at(x,y,new Uint8ClampedArray(54)));target.push(+yes);
 }
}
for(const [name,[w,h,offset,labels]] of Object.entries(require('./labels.json'))){
 const raw=fs.readFileSync(path.join(process.argv[2],name+'.rgb'));
 for(let i=0;i<labels.length;i++)add(raw.subarray(i*w*h*3),w,h,labels[i].map(([x,y,a,b])=>[x,y+offset,a,b]),labels[i].length ? .025 : .075);
}
for(let i=0;i<72;i++){
 const w=120,h=80,rect=[25+(i*7%40),24+i%11,15+i%45,7+i%22],rgb=Buffer.alloc(w*h*3);
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const [l,t,a,b]=rect,inside=x>=l&&x<l+a&&y>=t&&y<t+b;
  const tone=(inside?i%6*8:66+i%9*11)+random()*(i%4)*4;
  for(let k=0;k<3;k++)rgb[(y*w+x)*3+k]=tone+(i%3-1)*k;
 }
 add(rgb,w,h,[rect],.05);
}
// The expanded experiment is opt-in. Keep the production model reproducible.
if(process.argv[3]){
 require('./packaging.cjs')(add,random);
}
const N=target.length,order=Array.from(target.keys()),scores=new Float32Array(N),res=new Float32Array(N),trees=[];
const columns=Array.from({length:54},(_,k)=>Uint8Array.from(samples,f=>f[k]));
for(let round=0;round<96;round++){
 const tree=[];
 for(let i=0;i<N;i++)res[i]=target[i]-1/(1+Math.exp(-scores[i]));
 function grow(ids,depth){
  let s=0;for(const i of ids)s+=res[i];
  const n=ids.length;
  let best=s*s/n+.015,feat=-1,split;
  if(depth&&n>=24)for(let k=0;k<54;k++){
   if(random()<.18)continue;
   const count=new Uint32Array(256),bins=new Float64Array(256),col=columns[k];
   for(const i of ids){const j=col[i];count[j]++;bins[j]+=res[i]}
   let a=0,b=0;
   for(let j=0;j<255;j++){
    if(!count[j])continue;
    a+=count[j];b+=bins[j];
    if(a<10||n-a<10)continue;
    const gain=b*b/a+(s-b)*(s-b)/(n-a);
    if(gain>best){best=gain;feat=k;split=j+1}
   }
  }
  if(feat<0){
   let weight=2;
   for(const i of ids)weight+=Math.abs(res[i])*(1-Math.abs(res[i]));
   const delta=Math.round(200*Math.max(-2,Math.min(2,s/weight)));
   tree.push(-1,delta);
   for(const i of ids)scores[i]+=delta/1000;
   return;
  }
  const l=[],r=[],col=columns[feat],j=tree.length;
  for(const i of ids)(col[i]<split?l:r).push(i);
  tree.push(feat,split,0);grow(l,depth-1);tree[j+2]=tree.length;grow(r,depth-1);
 }
 grow(order,6);trees.push(tree);
}
const file=process.argv[3]||path.join(__dirname,'../../warehouse/parcels.js');
fs.writeFileSync(file,fs.readFileSync(path.join(__dirname,'../../warehouse/parcels.js'),'utf8').replace(/const parcelTrees=.*;/,'const parcelTrees='+JSON.stringify(trees)+';'));
console.log('Parcel samples',N,'model bytes',JSON.stringify(trees).length);
