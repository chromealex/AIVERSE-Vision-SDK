// Evaluate full-frame parcel masks directly against the PNG instances, including holes.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {evaluate}=require('./mask-metrics.cjs');
const {beltParcels,parcelMasks}=require('./cluster-model.cjs');
const manifest=require('./open-boxes.json');
const side=304, area=side*side, stride=area/8;
function unpack(bytes) {
  assert.equal(bytes.length,stride);
  const pixels=[];
  for(let i=0;i<area;i++)if(bytes[i>>3]&(1<<(i&7)))pixels.push(i);
  assert.ok(pixels.length,'Empty reference mask');
  return pixels;
}
function audit(folder,cached) {
  const read=name=>fs.readFileSync(path.join(folder,name));
  const names=JSON.parse(read('names.json')), truth=JSON.parse(read('test.json'));
  const raw=read('test.rgb'),bits=read('masks.bin');
  const size=names[0].split('/')[1];
  assert.ok(['304','152','76'].includes(size));
  assert.deepEqual(names,manifest.map(r=>'open-images/'+size+'/'+r.Subset+'/'+r.ImageID+'.jpg'));
  assert.equal(raw.length,area*3*names.length);
  assert.equal(truth.length,names.length);
  if(cached)assert.equal(cached.frames.length,names.length);
  let offset=0;
  const frames=names.map((image,i)=>{
    const rgb=raw.subarray(i*area*3,(i+1)*area*3);
    const ref=Object.keys(manifest[i].masks).map(()=>{
      const pixels=unpack(bits.subarray(offset,offset+stride));
      offset+=stride;
      return pixels;
    });
    assert.equal(truth[i].length,ref.length);
    let boxes;
    if(cached){
      const f=cached.frames[i];
      assert.equal(f.image,image);
      assert.equal(f.expected,ref.length);
      assert.equal(f.predicted,f.boxes.length);
      boxes=f.boxes.map(([x,y,w,h])=>({x,y,w,h}));
    }else boxes=beltParcels(rgb,side,side,3);
    for(const {x,y,w,h} of boxes)assert.ok([x,y,w,h].every(Number.isInteger)&&x>=0&&y>=0&&w>0&&h>0&&x+w<=side&&y+h<=side);
    const owner=parcelMasks(rgb,side,side,boxes,3);
    const masks=boxes.map(()=>new Set()),runs=boxes.map(()=>[]);
    for(let k=0;k<area;k++)if(owner[k]){
      const index=owner[k]-1,list=runs[index];
      masks[index].add(k);
      if(k%side&&owner[k]===owner[k-1])list[list.length-1]++;
      else list.push(k,1);
    }
    const detected=ref.map(()=>false),mask=evaluate(ref,masks,detected);
    const small=truth[i].map(([x,y,w,h])=>w*h<900);
    return {image,expected:ref.length,small,detected,mask,runs};
  });
  assert.equal(bits.length,offset);
  const flags=frames.flatMap(r=>r.detected), small=frames.flatMap(r=>r.detected.filter((_,i)=>r.small[i]));
  const matched=flags.filter(Boolean).length,predicted=frames.reduce((n,r)=>n+r.mask.length,0);
  return {mode:cached?'offline':'panel',side:Number(size),frames,summary:{
    expected:flags.length,predicted,matched,missed:flags.length-matched,unmatched:predicted-matched,
    smallExpected:small.length,smallMatched:small.filter(Boolean).length,
    recall:matched/flags.length,precision:predicted?matched/predicted:null}};
}
if(require.main===module){
  const [folder,out,file]=process.argv.slice(2);
  const result=audit(folder,file?JSON.parse(fs.readFileSync(file)):null);
  fs.writeFileSync(out,JSON.stringify(result)+'\n');
  console.log(result.mode,result.side,result.summary);
}
module.exports={audit,unpack};
