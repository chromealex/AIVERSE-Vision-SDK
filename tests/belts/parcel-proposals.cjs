// Offline only. Labels select diagnostic crops after production inference has finished.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {raster,evaluate}=require('./mask-metrics.cjs');
const W=304,N=W*W;
function instrument(){
  const src=['dense-count','cluster-weights','cluster-boxes','mask-weights','parcel-masks']
    .map(name=>fs.readFileSync(path.join(__dirname,'../../warehouse',name+'.js'),'utf8')).join('\n');
  return new Function('module',src+`
    const original=clusterView;
    let proposals;
    clusterView=(...args)=>{
      const boxes=original(...args);
      proposals.push(...boxes);
      return boxes;
    };
    return {parcelMasks,parcelOverlap,detect(rgb){
      proposals=[];
      const boxes=clusterParcels(rgb,304,304,3);
      return {boxes,proposals};
    }};
  `)(undefined);
}
function select(bounds,proposals,overlap){
  const best=new Set();
  for(const label of bounds){
    let score=0,choice;
    for(const box of proposals){
      const q=overlap(label,box);
      if(q>score){score=q;choice=box}
    }
    if(choice)best.add(choice);
  }
  return [...best];
}
function matches(model,rgb,ref,boxes){
  const owner=model.parcelMasks(rgb,W,W,boxes,3);
  const items=boxes.map(()=>new Set()),detected=ref.map(()=>false);
  for(let k=0;k<N;k++)if(owner[k])items[owner[k]-1].add(k);
  evaluate(ref,items,detected);
  return detected;
}
function group(row,a,b,c){
  assert.ok([a,b,c].every(x=>x.length===row.length&&x.every(t=>typeof t==='boolean')));
  for(let j=0;j<row.length;j++){
    const r=row[j];
    r.labels++;
    if(a[j])r.matched++;
    else if(b[j])r.selectedOnly++;
    else if(c[j])r.referenceOnly++;
    else r.unresolved++;
  }
}
function audit(dir){
  const read=name=>JSON.parse(fs.readFileSync(path.join(dir,name+'.json')));
  const names=read('names'),polygons=read('polygons'),rects=read('test');
  const raw=fs.readFileSync(path.join(dir,'test.rgb'));
  assert.ok(names.length&&new Set(names).size===names.length);
  assert.equal(raw.length,names.length*N*3);
  assert.equal(rects.length,names.length);
  assert.equal(polygons.length,names.length);
  const model=instrument();
  const bucket=()=>({labels:0,matched:0,selectedOnly:0,referenceOnly:0,unresolved:0});
  const groups={border:bucket(),smallInterior:bucket(),otherInterior:bucket()};
  const report={frames:names.length,production:{boxes:0,matched:0},
    diagnosticWithLabels:{selected:0,reference:0,groups}};
  for(let i=0;i<names.length;i++){
    const rgb=raw.subarray(i*3*N,(i+1)*3*N);
    const {boxes,proposals}=model.detect(rgb);
    const ref=polygons[i].map(raster);
    assert.equal(rects[i].length,ref.length);
    const bounds=rects[i].map(([x,y,w,h],j)=>{
      assert.ok([x,y,w,h].every(Number.isFinite)&&w>0&&h>0&&x>=0&&y>=0&&x+w<=W+.001&&y+h<=W+.001);
      const p=polygons[i][j],xs=p.filter((_,k)=>!(k%2)),ys=p.filter((_,k)=>k%2);
      assert.ok([Math.min(...xs)-x,Math.min(...ys)-y,Math.max(...xs)-x-w,Math.max(...ys)-y-h]
        .every(d=>Math.abs(d)<.01),'Mismatched polygon and bounds at '+names[i]+' #'+j);
      return {x,y,w,h};
    });
    const chosen=select(bounds,proposals,model.parcelOverlap);
    const a=matches(model,rgb,ref,boxes),b=matches(model,rgb,ref,chosen),c=matches(model,rgb,ref,bounds);
    report.production.boxes+=boxes.length;
    report.production.matched+=a.filter(Boolean).length;
    report.diagnosticWithLabels.selected+=b.filter(Boolean).length;
    report.diagnosticWithLabels.reference+=c.filter(Boolean).length;
    group(bounds.map(({x,y,w,h})=>Math.min(x,y,W-x-w,W-y-h)<2?groups.border:
      Math.min(w,h)<24?groups.smallInterior:groups.otherInterior),a,b,c);
  }
  return report;
}
module.exports={select,group,instrument,audit};
if(require.main===module)console.log(JSON.stringify(audit(process.argv[2]),null,2));
