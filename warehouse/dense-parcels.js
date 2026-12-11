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
function parcelCropAgreement(data,c,b,span,mirror){
  const size=88,plane=size*size;
  const x=new Float32Array(3*plane);
  const step=Math.sqrt(b.w*b.h)/span;
  for(let y=0;y<size;y++){
    const sy=Math.max(0,Math.min(302.999,b.y+b.h/2+(y+.5-size/2)*step-.5)),top=Math.floor(sy),ty=sy-top;
    for(let j=0;j<size;j++){
      const sx=Math.max(0,Math.min(302.999,b.x+b.w/2+(j+.5-size/2)*step-.5)),left=Math.floor(sx),tx=sx-left;
      const pos=y*size+(mirror?size-1-j:j);
      for(let z=0;z<3;z++){
        const a=(304*top+left)*c+z,d=a+304*c;
        const upper=data[a]*(1-tx)+data[a+c]*tx;
        const lower=data[d]*(1-tx)+data[d+c]*tx;
        x[z*plane+pos]=(upper*(1-ty)+lower*ty-128)/96;
      }
    }
  }
  const scores=parcelConvolve(x,size,3,denseParcelModel);
  const grid=size/8,area=grid*grid,i=(area-1)/2;
  const w=24*step*Math.exp(scores[i+3*area]),h=40*step*Math.exp(scores[i+4*area]);
  const box={x:b.x+b.w/2-w/2+scores[i+area]*8*step*(mirror?-1:1),y:b.y+b.h/2-h/2+scores[i+2*area]*8*step,w,h};
  return [scores[i],parcelOverlap(b,box)];
}

// Require four consistent views, hence at least two different scales.
// The crop can only confirm the original proposal, never move or duplicate it.
function confirmSmallParcel(check){
  let votes=0,remaining=8;
  for(const span of [20,26,32,38]){
    for(const mirror of [false,true]){
      const [score,iou]=check(span,mirror);
      if(score>=.5&&iou>=.75)votes++;
      if(votes>=4)return true;
      remaining--;
      if(votes+remaining<4)return false;
    }
  }
  return false;
}
function denseParcelBoxes(data,w,h,c=4){
  return selectDenseParcels(data,w,h,c,denseParcelCandidates(data,w,h,c));
}
function selectDenseParcels(data,w,h,c,candidates){
  return denseParcelSelect(candidates,-.8).filter(b=>{
    const rank=parcelQualityScore(parcelQualityFeatures(data,c,b,candidates));
    // Strong local evidence can survive weak segmentation of printed surfaces.
    if(rank>=6&&b.score>=.5)return true;
    const small=b.w*b.h<=1800&&b.score>=-.25&&rank>=-1;
    if(rank<=0&&!small)return false;
    const {logits}=parcelMaskCrop(data,w,h,b,c);
    let core=0;
    for(const v of logits)if(v>2)core++;
    // A small box has fewer distinct edge samples. Keep its original mask
    // decision when the learned appearance check also supports the box.
    const supported=b.score>=-.25&&core+45*b.score>=140&&rank>=(b.w*b.h<900?1:2);
    if(rank>0&&(supported||core+10*rank+20*b.score>=170))return true;
    return small&&core>=80&&core+45*b.score>=140&&
      confirmSmallParcel((span,mirror)=>parcelCropAgreement(data,c,b,span,mirror));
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

// Optional second look for cartons that cover a large part of the frame.
// The standard detector keeps priority and the two smaller views must agree.
function multiSizeParcelBoxes(data,w,h,c=4){
  const first=denseParcelCandidates(data,w,h,c);
  const boxes=selectDenseParcels(data,w,h,c,first);
  denseParcelModel??=denseParcelLayers.map(unpackCluster);
  const medium=clusterView(data,c,160,false,denseParcelModel,2.5);
  const eligible=b=>b.w*2>=b.h&&b.h*2>=b.w;
  const separate=b=>!boxes.some(a=>parcelOverlap(a,b)>.25);
  const cutoff=first.length?-.8:0;
  const proposals=denseParcelSelect(medium,cutoff).filter(b=>eligible(b)&&separate(b));
  if(!proposals.length)return boxes;
  const low=clusterView(data,c,112,false,denseParcelModel,2.5);
  const peers=denseParcelSelect(low,cutoff).filter(separate);
  let full;
  function quality(b,view){
    return parcelQualityScore(parcelQualityFeatures(data,c,b,view));
  }
  function support(b){
    let n=0;
    for(const v of parcelMaskCrop(data,w,h,b,c).logits)if(v>2)n++;
    return n;
  }
  for(const b of proposals){
    if(!separate(b))continue;
    const peer=peers.find(a=>parcelOverlap(a,b)>=.7);
    if(!peer)continue;
    const q=quality(b,medium),r=quality(peer,low);
    if(Math.min(q,r)<1||q+r<4||support(b)+support(peer)<200)continue;
    // Two coarse views can agree on the outside of an entire stack.
    // Require one original-scale centre consistent with both outlines.
    full??=first.length?first:clusterView(data,c,224,false,denseParcelModel,2.5);
    if(!full.some(a=>a.score>=cutoff&&parcelOverlap(a,b)>=.7&&parcelOverlap(a,peer)>=.7))continue;
    boxes.push(b);
  }
  return boxes;
}
