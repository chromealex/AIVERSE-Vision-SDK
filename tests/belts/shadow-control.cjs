// Check the whole negative clip with the same one-second sampling as parcel-audit.
const {execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const path=require('node:path');
const {beltParcels}=require('../../warehouse/parcels.js');
const clip=path.join(process.argv[2],'Extra','Krispy_Kreme.ogv');
const w=360,h=240,size=w*h*3;
const raw=execFileSync('ffmpeg',['-v','error','-i',clip,'-vf','fps=1,scale=360:240',
  '-f','rawvideo','-pix_fmt','rgb24','-'],{maxBuffer:128*1024*1024});
assert.equal(raw.length%size,0);
assert.ok(raw.length>=86*size,'Missing shadow control at sample 85');
for(let i=0;i<raw.length/size;i++){
  const rgb=raw.subarray(i*size,(i+1)*size);
  assert.deepEqual(beltParcels(rgb,w,h,3),[], 'Unexpected parcel at sample '+i);
}
console.log(raw.length/size,'empty samples verified');

// Synthetic contrast controls on the same negative frame. These validate the
// guard, not recall on real black parcels. The detector sees the whole frame.
for(const shade of [5,15,28])for(const gray of [90,120]){
  const frame=Buffer.from(raw.subarray(85*size,86*size));
  for(let y=155;y<235;y++)for(let x=80;x<240;x++){
    const i=(y*w+x)*3;
    frame.fill(x>=120&&x<170&&y>=180&&y<204?shade:gray,i,i+3);
  }
  const boxes=beltParcels(frame,w,h,3);
  assert.equal(boxes.length,1);
  const [b]=boxes;
  assert.ok(b.x<=145&&145<b.x+b.w&&b.y<=192&&192<b.y+b.h);
}
console.log('Six synthetic contrast checks passed');
