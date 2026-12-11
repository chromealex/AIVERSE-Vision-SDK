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
let cartonPatchModel,printedPatchModel;
function cartonPatchScore(data,c,b,flipX=false,flipY=false,printed=false){
  const x=new Float32Array(3*1024);
  for(let j=0;j<32;j++){
    const py=Math.max(0,Math.min(303,Math.floor(b.y+((j+.5)/20-.3)*b.h)));
    for(let i=0;i<32;i++){
      const px=Math.max(0,Math.min(303,Math.floor(b.x+((i+.5)/20-.3)*b.w)));
      const p=(py*304+px)*c;
      const index=(flipY?31-j:j)*32+(flipX?31-i:i);
      for(let z=0;z<3;z++)x[z*1024+index]=data[p+z];
    }
  }
  if(printed){
    printedPatchModel??=printedPatchLayers.map(unpackCluster);
    for(let i=0;i<x.length;i++)x[i]=(x[i]-128)/96;
  }else for(let z=0;z<3;z++){
    const start=z*1024;
    let sum=0,sq=0;
    for(let i=start;i<start+1024;i++){sum+=x[i];sq+=x[i]*x[i]}
    const mean=sum/1024,scale=Math.sqrt(Math.max(576,sq/1024-mean*mean));
    for(let i=start;i<start+1024;i++)x[i]=(x[i]-mean)/scale;
  }
  if(!printed)cartonPatchModel??=cartonPatchLayers.map(unpackCluster);
  const scores=parcelConvolve(x,32,3,printed?printedPatchModel:cartonPatchModel);
  let total=0;
  for(const s of scores)total+=s;
  return total/scores.length;
}

// A faint proposal needs two independent checks. The patch classifier
// sees local context, while the mask must survive a change of crop size.
function consistentCartonPatch(b,predict){
  const direct=predict(false,false);
  if(direct<2)return false;
  const reflected=predict(true,false);
  if(reflected<2)return false;
  if(Math.min(direct,reflected)>=4)return true;
  return Math.min(b.w,b.h)>=.55*Math.max(b.w,b.h)&&
    predict(false,true)>=2&&predict(true,true)>=2;
}

function stableCartonMask(b,render,minimum=.8){
  const original=render(b);
  for(const s of [.8,1.25]){
    const other=render({x:b.x+(1-s)*b.w/2,y:b.y+(1-s)*b.h/2,w:b.w*s,h:b.h*s});
    let shared=0,union=0;
    for(let i=0;i<original.length;i++){
      if(original[i]||other[i])union++;
      if(original[i]&&other[i])shared++;
    }
    if(!union||shared<minimum*union)return false;
  }
  return true;
}

function restoreCartonPatches(data,w,h,c,boxes,rejected){
  for(const b of rejected){
    // Do not validate a 1.25x crop against repeated edge pixels.
    if(Math.min(b.x,w-b.x-b.w)<b.w/8||Math.min(b.y,h-b.y-b.h)<b.h/8)continue;
    if(boxes.some(a=>parcelOverlap(a,b)>.25))continue;
    if(!consistentCartonPatch(b,(x,y)=>cartonPatchScore(data,c,b,x,y)))continue;
    if(stableCartonMask(b,a=>parcelMasks(data,w,h,[a],c)))boxes.push(b);
  }
  return boxes;
}

function denseParcelBoxes(data,w,h,c=4){
  return selectDenseParcels(data,w,h,c,denseParcelCandidates(data,w,h,c));
}
function selectDenseParcels(data,w,h,c,candidates,rejected){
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
    if(small&&core>=80&&core+45*b.score>=140&&
       confirmSmallParcel((span,mirror)=>parcelCropAgreement(data,c,b,span,mirror)))return true;
    if(rejected&&rank>0&&core>=100)rejected.push(b);
    return false;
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

function parcelSurfaceRegions(data,c){
  // Estimate the dominant surface on each scanline, using one median per colour channel.
  const grid=76,n=grid*grid,values=new Float32Array(n*3),med=new Float32Array(grid*3);
  for(let y=0;y<grid;y++){
    for(let x=0;x<grid;x++){
      const p=((y*4+1)*304+4*x+1)*c;
      for(let z=0;z<3;z++)values[3*(y*grid+x)+z]=(data[p+z]+data[p+c+z]+data[p+304*c+z]+data[p+305*c+z])*.25;
    }
    for(let z=0;z<3;z++){
      const a=[];for(let x=0;x<grid;x++)a.push(values[3*(y*grid+x)+z]);
      med[3*y+z]=a.sort((a,b)=>a-b)[38];
    }
  }
  const delta=new Float32Array(n);
  let uniform=0,clipped=0;
  for(let y=0;y<grid;y++)for(let x=0;x<grid;x++){
    const i=y*grid+x;
    for(let z=0;z<3;z++)delta[i]=Math.max(delta[i],Math.abs(values[i*3+z]-med[3*y+z]));
    if(delta[i]<24)uniform++;
    if(values[i*3+1]<12||values[i*3+1]>243)clipped++;
  }
  // The surface must dominate the frame. Exclude heavily clipped images.
  if(uniform<n/2||clipped>=n*.1)return [];
  const rows=[];
  for(const t of [28,44,64]){
    const m=new Uint8Array(n);
    for(let k=grid+1;k<n-grid-1;k++){
      if(k%grid===0||k%grid===grid-1)continue;
      let s=0;
      for(const d of [-77,-76,-75,-1,0,1,75,76,77])if(delta[k+d]>t)s++;
      m[k]=s>=5?1:0;
    }
    for(let i=0;i<n;i++){
      if(!m[i])continue;
      const queue=[i];m[i]=0;
      let l=grid,r=0,top=grid,bottom=0;
      for(let j=0;j<queue.length;j++){
        const k=queue[j],x=k%grid,y=Math.floor(k/grid);
        l=Math.min(l,x);r=Math.max(r,x);top=Math.min(top,y);bottom=Math.max(bottom,y);
        for(const v of [k-1,k+1,k-grid,k+grid])if(m[v]){m[v]=0;queue.push(v)}
      }
      const w=r-l+1,h=bottom-top+1,fill=queue.length/(w*h);
      if(Math.min(w,h)<4||Math.min(l,top,75-r,75-bottom)<2||fill<.4)continue;
      rows.push({x:l*4,y:top*4,w:w*4,h:h*4,t,fill});
    }
  }
  // Keep a connected region only if its outline survives a contrast change.
  return rows.filter(b=>b.t===44&&b.fill>=.55&&
    rows.some(a=>a.t!==b.t&&parcelOverlap(a,b)>.7));
}

function addSurfaceParcels(boxes,regions,medium,low){
  const views=medium.concat(low);
  const separate=b=>boxes.every(a=>parcelOverlap(a,b)<=.25);
  for(const region of regions){
    if(!separate(region))continue;
    let best;
    for(const a of views){
      if(a.score>=-1.2&&(!best||a.score>best.score)&&parcelOverlap(a,region)>=.4)best=a;
    }
    if(!best)continue;
    // A printed label can be much smaller than its carton. Conversely, a
    // connected region spanning two neighbouring cartons can be too large.
    const ratio=region.w*region.h/(best.w*best.h);
    if(ratio<.5||ratio>2)continue;
    if(Math.abs(best.x+best.w/2-region.x-region.w/2)>region.w/3||
       Math.abs(best.y+best.h/2-region.y-region.h/2)>region.h/3)continue;
    if(ratio>1.5&&views.some(a=>a.score>=-.8&&parcelOverlap(a,best)<.25&&parcelOverlap(a,region)>.15))continue;
    // Use the outer extent to keep low-contrast sides. Retain a quarter
    // of the component estimate to limit expansion into shadows.
    const left=Math.min(region.x,best.x),top=Math.min(region.y,best.y);
    const right=Math.max(region.x+region.w,best.x+best.w);
    const bottom=Math.max(region.y+region.h,best.y+best.h);
    const box={x:Math.round((3*left+region.x)/4),y:Math.round((3*top+region.y)/4),
      w:Math.round((3*(right-left)+region.w)/4),h:Math.round((3*(bottom-top)+region.h)/4),
      score:best.score};
    if(separate(box))boxes.push(box);
  }
  return boxes;
}

// A second detector scale must support the same carton. Only then pay
// for the reflected masks, once per surviving ambiguous proposal.
function mirroredParcelAgreement(box,w,h,original,render){
  // Agreement can be misleading on a narrow strip spanning two cartons.
  // Require a solid foreground inside the original proposal.
  let inside=0;
  for(let y=box.y;y<box.y+box.h;y++)for(let x=box.x;x<box.x+box.w;x++)
    if(original[y*w+x])inside++;
  if(inside<.55*box.w*box.h)return false;
  for(const scale of [1,.9,1.1]){
    const reflected=render({x:w-box.x-box.w+(1-scale)*box.w/2,
      y:box.y+(1-scale)*box.h/2,w:box.w*scale,h:box.h*scale});
    let shared=0,union=0;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const left=original[y*w+x],right=reflected[y*w+w-1-x];
      if(left||right)union++;
      if(left&&right)shared++;
    }
    if(!union||shared*10<9*union)return false;
  }
  return true;
}

// Reflections of a uniform highlight can agree at every scale. Require
// contrast across the middle half of the proposed foreground, so a thin
// strip of background does not count as texture.
function parcelForegroundContrast(data,c,mask){
  const histogram=new Uint32Array(256);
  let count=0;
  for(let i=0;i<mask.length;i++)if(mask[i]){
    const p=i*c;
    histogram[Math.round((data[p]+data[p+1]+data[p+2])/3)]++;
    count++;
  }
  if(!count)return false;
  let lo=-1,total=0;
  for(let i=0;i<histogram.length;i++){
    total+=histogram[i];
    if(lo<0&&4*total>=count)lo=i;
    if(4*total>=3*count)return i-lo>=16;
  }
  return false;
}

function restoreMirroredParcels(data,w,h,c,boxes,rejected,medium){
  let reflected;
  for(const b of rejected){
    if(boxes.some(a=>parcelOverlap(a,b)>.25))continue;
    if(!medium.some(a=>a.score>=-.8&&parcelOverlap(a,b)>.6))continue;
    if(cartonPatchScore(data,c,b)<1||cartonPatchScore(data,c,b,true)<1)continue;
    if(!reflected){
      reflected=new Uint8Array(w*h*c);
      for(let y=0;y<h;y++)for(let x=0;x<w;x++)for(let z=0;z<c;z++)
        reflected[(y*w+w-1-x)*c+z]=data[(y*w+x)*c+z];
    }
    const original=parcelMasks(data,w,h,[b],c);
    if(!parcelForegroundContrast(data,c,original))continue;
    if(mirroredParcelAgreement(b,w,h,original,a=>parcelMasks(reflected,w,h,[a],c)))boxes.push(b);
  }
  return boxes;
}

// Optional second look for cartons that cover a large part of the frame.
// The standard detector keeps priority and the two smaller views must agree.
// Supplemental detector for light cartons with blue print. Never replace an accepted box.
function repeatedPrint(data,c,b){
  const {x,y,w,h}=b;
  let ink=0,light=0,joint=0;
  for(let j=y;j<y+h;j++)for(let i=x;i<x+w;i++){
    const k=(304*j+i)*c,r=data[k],g=data[k+1],z=data[k+2];
    const blue=printedInk(r,g,z),bright=Math.min(r,g,z)>185;
    if(blue)ink++;
    if(bright)light++;
    if(blue&&bright)joint++;
  }
  return ink>=w*h*.22&&light>=w*h*.36&&joint>=w*h*.08;
}
function recoverPrintGroup(data,c,boxes,direct,mirror,finer){
  const fresh=[];
  for(const b of denseParcelSelect(direct,-1.2)){
    const {x,y,w,h}=b;
    if(Math.min(w,h)<14||Math.max(w,h)>64||Math.min(x,y,304-x-w,304-y-h)<3)continue;
    if(!repeatedPrint(data,c,b))continue;
    if(!mirror().some(a=>a.score>=-1.2&&parcelOverlap(a,b)>=.55))continue;
    let core=0;
    for(const v of parcelMaskCrop(data,304,304,b,c).logits)if(v>2)core++;
    if(core<40)continue;
    fresh.push(b);
  }
  if(fresh.length<2)return boxes;
  for(const b of fresh){
    if(boxes.some(a=>parcelOverlap(a,b)>=.25))continue;
    if(!fresh.some(a=>a!==b&&parcelOverlap(a,b)<.2&&Math.min(a.w*a.h,b.w*b.h)>.4*Math.max(a.w*a.h,b.w*b.h)))continue;
    if(![0,1,2,3].every(q=>cartonPatchScore(data,c,b,q&1,q&2,true)>=0))continue;
    const fine=finer().filter(a=>a.score>=-1.2&&parcelOverlap(a,b)>=.25);
    if(!fine.some(a=>parcelOverlap(a,b)>=.6))continue;
    if(fine.some(a=>fine.some(v=>a!==v&&parcelOverlap(a,v)<.20)))continue;
    if(stableCartonMask(b,a=>parcelMasks(data,304,304,[a],c),.60))boxes.push(b);
  }
  return boxes;
}
let printedCartonModel;
function printedInk(r,g,b){
  return g-r>12&&b-r>20&&g>140&&b>165;
}
// Confirm uncertain boxes only after the existing detections have priority.
function printedPatchAgreement(score){
  let sum=0;
  for(const [x,y] of [[false,false],[true,false],[false,true],[true,true]]){
    const value=score(x,y);
    if(!(value>=3))return false;
    sum+=value;
  }
  return sum>=20;
}
function recoverPrintedPatches(candidates,boxes,peer,verify){
  for(const b of candidates){
    const {x,y,w,h}=b;
    if(Math.min(w,h)<14||Math.max(w,h)>64||Math.min(x,y,304-x-w,304-y-h)<3)continue;
    if(boxes.some(a=>parcelOverlap(a,b)>=.25))continue;
    if(verify(b)&&peer(b))boxes.push(b);
  }
  return boxes;
}
function restorePrintedCartons(data,c,boxes,reference){
  // A qualifying 14 x 14 crop must contain at least 20 blue pixels.
  let ink=0;
  for(let i=0;i<data.length&&ink<20;i+=c)
    if(printedInk(data[i],data[i+1],data[i+2]))ink++;
  if(ink<20)return boxes;
  printedCartonModel??=sortingLayers.map(unpackCluster);
  const view=flip=>clusterView(data,c,224,flip,printedCartonModel,2.5);
  let mirror,full;
  const direct=view(false);
  for(const candidate of denseParcelSelect(direct,0)){
    const {x,y,w,h}=candidate;
    if(Math.min(w,h)<14||Math.max(w,h)>64||Math.min(x,y,304-x-w,304-y-h)<3)continue;
    if(boxes.some(a=>parcelOverlap(a,candidate)>=.25))continue;
    let blue=0,white=0;
    for(let j=y;j<y+h;j++)for(let i=x;i<x+w;i++){
      const k=(304*j+i)*c,r=data[k],g=data[k+1],b=data[k+2];
      if(printedInk(r,g,b))blue++;
      if(Math.min(r,g,b)>185)white++;
    }
    if(blue<=w*h*.1||white<=w*h*.4)continue;
    mirror??=view(true);
    if(!mirror.some(a=>a.score>=0&&parcelOverlap(a,candidate)>=.6))continue;
    full??=reference();
    if(!full.some(a=>parcelOverlap(a,candidate)>=.45))continue;
    let core=0;
    for(const v of parcelMaskCrop(data,304,304,candidate,c).logits)if(v>2)core++;
    if(core>=90)boxes.push(candidate);
  }
  const agree=b=>(mirror??=view(true)).some(a=>a.score>=-1&&parcelOverlap(a,b)>=.60);
  function verify(b){
    let ink=0;
    for(let j=b.y;j<b.y+b.h;j++)for(let i=b.x;i<b.x+b.w;i++){
      const k=(304*j+i)*c;
      if(printedInk(data[k],data[k+1],data[k+2]))ink++;
    }
    if(ink<=b.w*b.h*.1)return false;
    if(!printedPatchAgreement((x,y)=>cartonPatchScore(data,c,b,x,y,true)))return false;
    let core=0;
    for(const v of parcelMaskCrop(data,304,304,b,c).logits)if(v>2)core++;
    return core>=90;
  }
  recoverPrintedPatches(denseParcelSelect(direct,-1),boxes,agree,verify);
  let fine;
  return recoverPrintGroup(data,c,boxes,direct,()=>mirror??=view(true),()=>fine??=denseParcelSelect(clusterView(data,c,256,false,printedCartonModel,2.5),-1.2));
}
function multiSizeParcelBoxes(data,w,h,c=4){
  const first=denseParcelCandidates(data,w,h,c);
  const rejected=[];
  const boxes=selectDenseParcels(data,w,h,c,first,rejected);
  let full;
  const finish=()=>{
    restoreCartonPatches(data,w,h,c,boxes,rejected);
    restoreMirroredParcels(data,w,h,c,boxes,rejected,medium);
    return restorePrintedCartons(data,c,boxes,()=>full??(first.length?first:clusterView(data,c,224,false,denseParcelModel,2.5)));
  };
  denseParcelModel??=denseParcelLayers.map(unpackCluster);
  const medium=clusterView(data,c,160,false,denseParcelModel,2.5);
  const eligible=b=>b.w*2>=b.h&&b.h*2>=b.w;
  const separate=b=>!boxes.some(a=>parcelOverlap(a,b)>.25);
  const cutoff=first.length?-.8:0;
  const proposals=denseParcelSelect(medium,cutoff).filter(b=>eligible(b)&&separate(b));
  const regions=parcelSurfaceRegions(data,c);
  if(!proposals.length&&!regions.length)return finish();
  const low=clusterView(data,c,112,false,denseParcelModel,2.5);
  const peers=denseParcelSelect(low,cutoff).filter(separate);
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
  addSurfaceParcels(boxes,regions,medium,low);
  return finish();
}
