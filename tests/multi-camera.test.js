const {test}=require('node:test');
const assert=require('node:assert/strict');
const {multiCamera,floorMap}=require('../warehouse/multi-camera.js');
const obj=(localId,x,category='parcel',y=.4)=>({localId,category,point:[x,y]});
const view=(camera,objects,ms=0)=>({camera,objects,ms});
const pair=(a,b,t=0)=>[view('left',a,t),view('right',b,t)];
const ids=views=>views.map(v=>v.objects.map(o=>o.globalId));
test('three views, arbitrary classes, reversed detection order and brief occlusion',()=>{
 const t=multiCamera();
 for(let i=0;i<80;i++){
  const a=[obj(2,.1,'person'),obj(3,.3,'forklift'),obj(4,.3,'custom:blue crate')];
  const b=a.map((o,j)=>({...o,localId:9-j})).reverse();
  const c=b.map(o=>({...o,localId:o.localId+10}));
  assert.deepEqual(ids(t.frame([...pair(a,i===20?[]:b,i*40),view('rear',c,i*40)])),[[1,2,3],i===20?[]:[3,2,1],[3,2,1]]);
 }
 assert.equal(t.total,3);assert.equal(t.count('forklift'),1);
});
test('perspective, mirror and normalized projection',()=>{
 for(const corners of [[[11,12],[612,36],[511,290],[32,350]],[[600,40],[70,70],[0,360],[610,315]]]){
  const m=floorMap(corners);
  for(const p of [[0,0],[.25,.78],[1,1],[0,1]]) {
   const q=m.project(m.unproject(p));assert.ok(Math.hypot(p[0]-q[0],p[1]-q[1])<1e-8);
  }
 }
 assert.throws(()=>floorMap([[0,0],[1,1],[0,1],[1,0]]));
});
test('neighbours and chain matches stay undecided without inflating the count',()=>{
 const t=multiCamera();
 assert.deepEqual(ids(t.frame(pair([obj(1,.4),obj(2,.45)],[obj(1,.42)]))),[[null,null],[null]]);
 assert.equal(t.total,0);
 assert.deepEqual(ids(t.frame([...pair([obj(1,.4)],[obj(2,.45)]),view('third',[obj(0,.5)])])),[[null],[null],[null]]);
 assert.equal(t.total,0);
});
test('brief handoff only, expiry, reset, invalid time and outside plane',()=>{
 const t=multiCamera();
 assert.deepEqual(ids(t.frame(pair([obj(1,.4)],[]))),[[1],[]]);
 assert.deepEqual(ids(t.frame(pair([],[obj(8,.42)],150))),[[],[1]]);
 assert.throws(()=>t.frame([view('left',[],200),view('right',[],400)]));
 assert.deepEqual(ids(t.frame(pair([],[obj(8,.48),obj(9,-1)],1200))),[[],[2,null]]);
 assert.throws(()=>t.frame(pair([],[],0)));
 t.reset();assert.equal(t.total,0);assert.equal(t.count('parcel'),0);
 assert.throws(()=>t.frame(pair([obj(1,.2),obj(1,.3)],[])));
 assert.throws(()=>t.frame([view('x',[]),view('x',[])]));
});
test('known IDs cannot be welded together when two parcels cross',()=>{
 const t=multiCamera();
 assert.deepEqual(ids(t.frame(pair([obj(1,.1)],[obj(1,.8)]))),[[1],[2]]);
 assert.deepEqual(ids(t.frame(pair([obj(1,.4)],[obj(1,.41)],80))),[[null],[null]]);
 assert.deepEqual(ids(t.frame(pair([obj(1,.55)],[obj(1,.22)],160))),[[1],[2]]);
 assert.equal(t.total,2);
});
test('two camera-local numbers are never used as a global identity',()=>{
 const t=multiCamera();
 assert.deepEqual(ids(t.frame(pair([obj(7,.15),obj(5,.85)],[obj(7,.85),obj(5,.15)]))),[[1,2],[2,1]]);
 assert.deepEqual(ids(t.frame(pair([obj(5,.8),obj(7,.18)],[obj(7,.8),obj(5,.18)],50))),[[2,1],[2,1]]);
 assert.equal(t.total,2);
});
test('a short handoff with multiple candidate parcels is not guessed',()=>{
 const t=multiCamera();
 t.frame(pair([obj(2,.3),obj(3,.39)],[]));
 assert.deepEqual(ids(t.frame(pair([],[obj(2,.35)],50))),[[],[null]]);
 assert.equal(t.total,2);
});
test('offline panel includes the local detector and associations with no external scripts',()=>{
 const html=require('node:fs').readFileSync(require('node:path').join(__dirname,'..','Multi-Camera-Desk.html'),'utf8');
 assert.ok(Buffer.byteLength(html)<=1048576);
 assert.doesNotMatch(html,/<script[^>]+src=/);
 assert.match(html,/function multiCamera\(/);
 assert.match(html,/function beltParcels\(/);
 for(const [,script] of html.matchAll(/<script>([\s\S]*?)<\/script>/g))new Function(script);
});
