// One 224px pass. Each cell regresses a centre and log width/height.
let denseParcelModel;
function denseParcelCandidates(data,w,h,c=4){
  if(w!==304||h!==304||![3,4].includes(c)||data.length!==w*h*c)
    throw Error('Expected 304 × 304 RGB or RGBA parcel input');
  const texture=parcelTexture(data,w,h,c);
  let evidence=clusterGate[0];
  for(let i=0;i<texture.length;i++)evidence+=texture[i]*clusterGate[i+1];
  if(texture[1]<4||evidence<0)return [];
  denseParcelModel??=denseParcelLayers.map(unpackCluster);
  return clusterView(data,c,224,false,denseParcelModel,2.5);
}
function denseParcelSelect(candidates,minimum){
  const boxes=[];
  for(const b of candidates.filter(b=>b.score>=minimum).sort((a,b)=>b.score-a.score)){
    if(!boxes.some(a=>parcelOverlap(a,b)>.4))boxes.push(b);
  }
  return boxes;
}
function denseParcelBoxes(data,w,h,c=4){
  const candidates=denseParcelCandidates(data,w,h,c);
  return denseParcelSelect(candidates,-.8).filter(b=>{
    const rank=parcelQualityScore(parcelQualityFeatures(data,c,b,candidates));
    // Strong local evidence can survive weak segmentation of printed surfaces.
    if(rank>=6&&b.score>=.5)return true;
    if(rank<=0)return false;
    const {logits}=parcelMaskCrop(data,w,h,b,c);
    let core=0;
    for(const v of logits)if(v>2)core++;
    // A small box has fewer distinct edge samples. Keep its original mask
    // decision when the learned appearance check also supports the box.
    const supported=b.score>=-.25&&core+45*b.score>=140&&rank>=(b.w*b.h<900?1:2);
    return supported||core+10*rank+20*b.score>=170;
  });
}

// Keep the 0.7.15 decision available for side-by-side review.
function originalParcelBoxes(data,w,h,c=4){
  const candidates=denseParcelCandidates(data,w,h,c);
  return denseParcelSelect(candidates,-.25).filter(b=>{
    // Combine the centre logit with the confident portion of its 24x24 mask.
    const {logits}=parcelMaskCrop(data,w,h,b,c);
    let core=0;
    for(const v of logits)if(v>2)core++;
    return core+45*b.score>=140;
  });
}
