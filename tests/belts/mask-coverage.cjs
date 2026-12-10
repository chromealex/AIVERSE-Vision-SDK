// Offline diagnostics only. Never feed reference locations into the detector.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {raster, evaluate} = require('./mask-metrics.cjs');
const W = 304;

function bounds(p) {
  assert.ok(Array.isArray(p) && p.length >= 6 && p.length % 2 === 0);
  let l=W, t=W, r=0, b=0;
  for (let k=0; k<p.length; k+=2) {
    const x=p[k], y=p[k+1];
    assert.ok(Number.isFinite(x) && Number.isFinite(y) && x>=0 && y>=0 && x<=W && y<=W);
    l=Math.min(l,x); t=Math.min(t,y); r=Math.max(r,x); b=Math.max(b,y);
  }
  assert.ok(r>l && b>t);
  return [l,t,r,b];
}

function decode(runs) {
  const owner = new Uint32Array(W*W);
  const masks = runs.map((list,i) => {
    assert.ok(Array.isArray(list) && list.length % 2 === 0);
    const pixels = new Set();
    for (let k=0; k<list.length; k+=2) {
      const start=list[k], n=list[k+1];
      assert.ok(Number.isInteger(start) && start>=0 && start<W*W &&
                Number.isInteger(n) && n>0 && start%W+n<=W, 'Bad mask run');
      for (let p=start; p<start+n; p++) {
        assert.equal(owner[p],0,'Overlapping parcel masks');
        owner[p]=i+1;
        pixels.add(p);
      }
    }
    return pixels;
  });
  return {owner,masks};
}

// Ambiguous reference pixels cannot establish that two parcels were merged.
function mixedMasks(refs,masks,scores) {
  const unique=new Int32Array(W*W);
  refs.forEach((pixels,j)=>{
    for(const k of pixels)unique[k]=unique[k]===0?j+1:-1;
  });
  const result=[];
  masks.forEach((pixels,index)=>{
    const counts=new Map();
    for(const k of pixels){
      const label=unique[k]-1;
      if(label>=0)counts.set(label,(counts.get(label)||0)+1);
    }
    const labels=[...counts].filter(([,n])=>5*n>=pixels.size).sort(([a],[b])=>a-b);
    if(labels.length>=2)result.push({index,area:pixels.size,matched:scores[index]>=.5,labels});
  });
  return result;
}

function inspect(polygons,frame,mixed) {
  assert.equal(frame.expected,polygons.length);
  const boxes=polygons.map(bounds), refs=polygons.map(raster);
  const {owner,masks}=decode(frame.runs);
  const hits=refs.map(()=>false);
  const scores=evaluate(refs,masks,hits);
  assert.deepEqual(scores,frame.mask,'Mask scores disagree with the reference polygons');
  assert.deepEqual(hits,frame.detected,'Outdated per-instance matches');
  if(mixed)mixed.push(...mixedMasks(refs,masks,scores));
  const counts=refs.map(pixels => {
    const row=new Map();
    for (const p of pixels) if (owner[p]) row.set(owner[p],(row.get(owner[p])||0)+1);
    return row;
  });
  const majorities=Array(masks.length+1).fill(0);
  counts.forEach((row,i)=>{
    for (const [id,n] of row) if (2*n>refs[i].length) majorities[id]++;
  });
  return boxes.map(([l,t,r,b],i)=>{
    const near=boxes.some(([x,y,u,v],j)=>j!==i && Math.max(x-r,l-u,y-b,t-v)<=3);
    const area=(r-l)*(b-t), size=area<900?'small':area<2500?'medium':'large';
    const pixels=refs[i].length;
    const covered=[...counts[i].values()].reduce((a,b)=>a+b,0);
    const shared=[...counts[i]].some(([id,n])=>2*n>pixels && majorities[id]>1);
    const outcome=hits[i]?'matched':!pixels?'unscorable':!covered?'untouched':
      shared?'sharedMajority':2*covered<pixels?'minority':'otherMiss';
    return {size,near,outcome,pixels,covered};
  });
}

function audit(names,polygons,report) {
  assert.ok(names.length && names.length===new Set(names).size);
  assert.equal(names.length,polygons.length);
  assert.equal(names.length,report.frames.length);
  const groups={};
  let predicted=0;
  const frames=report.frames.map((frame,i)=>{
    assert.equal(frame.image,names[i]);
    const mixed=[];
    const labels=inspect(polygons[i],frame,mixed);
    predicted+=frame.runs.length;
    for (const {size,near,outcome} of labels) {
      const spacing=near?'near':'isolated';
      for (const key of ['all',size,spacing,size+'-'+spacing]) {
        const g=groups[key]??={expected:0,matched:0,untouched:0,minority:0,sharedMajority:0,otherMiss:0,unscorable:0};
        g.expected++; g[outcome]++;
      }
    }
    return {image:frame.image,labels,mixed};
  });
  const matched=groups.all?.matched??0;
  const totals={expected:groups.all?.expected??0,predicted,matched,unmatched:predicted-matched};
  for (const [key,value] of Object.entries(totals)) assert.equal(report.summary.mask[key],value,key);
  return {totals,groups,frames};
}

if (require.main===module) {
  const [dir,input]=process.argv.slice(2);
  const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
  const result=audit(read(path.join(dir,'names.json')),read(path.join(dir,'polygons.json')),read(input));
  console.log(JSON.stringify(result));
}
module.exports={audit,inspect};
