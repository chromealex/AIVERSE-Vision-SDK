// Input is the same square conveyor crop used by the Package-Seg evaluation.
let clusterModel;
function unpackCluster([stride,k,n,encoded]){
  const bytes=Uint8Array.from(atob(encoded),ch=>ch.charCodeAt(0));
  const params=new DataView(bytes.buffer);
  const weights=new Float32Array(bytes.length-8*n),bias=new Float32Array(n);
  for(let i=0;i<n;i++){
    const scale=params.getFloat32(4*i,true);
    bias[i]=params.getFloat32(4*(i+n),true);
    for(let j=i*weights.length/n;j<(i+1)*weights.length/n;j++)
      weights[j]=params.getInt8(8*n+j)*scale;
  }
  return {stride,k,n,weights,bias};
}
function clusterParcels(data,w,h,c=4){
  if(w!==304||h!==304||![3,4].includes(c)||data.length!==w*h*c)
    throw Error('Expected 304 × 304 RGB or RGBA parcel input');
  const texture=parcelTexture(data,w,h,c);
  let evidence=clusterGate[0];
  for(let i=0;i<texture.length;i++)evidence+=texture[i]*clusterGate[i+1];
  if(texture[1]<4||evidence<0)return [];
  clusterModel??=clusterLayers.map(unpackCluster);
  const direct=clusterView(data,c,152,false);
  const mirrored=clusterView(data,c,152,true);
  const smallParcels=clusterView(data,c,224,false);
  const largeParcels=clusterView(data,c,112,false);
  const boxes=reconcileParcelScales(direct,mirrored,smallParcels,largeParcels,
    b=>parcelCore(parcelMaskCrop(data,w,h,b,c).logits));
  return recoverStableParcels(boxes,direct,[mirrored,smallParcels,largeParcels],
    b=>parcelMasks(data,w,h,[b],c));
}

// Recheck only direct-view proposals with independent geometric support.
// A true boundary should survive both a tighter and a wider crop.
function recoverStableParcels(boxes,direct,others,render){
  const found=boxes.slice();
  for(const b of direct.filter(b=>b.score>=-.5).sort((a,b)=>b.score-a.score)){
    // Keep the entire expanded mask input inside the image. Clamped edge
    // pixels can make a cropped machine part look stable at both scales.
    const margin=(1.35*1.4-1)/2;
    if(Math.min(b.x,304-b.x-b.w)<margin*b.w||Math.min(b.y,304-b.y-b.h)<margin*b.h)continue;
    if(found.some(a=>parcelOverlap(a,b)>.3)||
       !others.some(view=>view.some(a=>a.score>=-1.2&&parcelOverlap(a,b)>=.8)))continue;
    const mask=render(b);
    function stable(scale,threshold){
      const other=render({x:b.x+(1-scale)*b.w/2,y:b.y+(1-scale)*b.h/2,w:b.w*scale,h:b.h*scale});
      let union=0,both=0;
      for(let i=0;i<mask.length;i++){
        if(mask[i]||other[i])union++;
        if(mask[i]&&other[i])both++;
      }
      return union>0&&both>=threshold*union;
    }
    if(stable(.85,.85)&&stable(1.35,.8))found.push(b);
  }
  return found;
}

// Sample the original raster at each scale. Never resize a previous view.
function clusterView(data,c,inputSize,mirror,layers=clusterModel,vertical=1.5){
  let size=inputSize,channels=3,x=new Float32Array(size*size*3);
  const scale=304/size;
  for(let y=0;y<size;y++){
    const sy=(y+.5)*scale-.5,top=Math.floor(sy),ty=sy-top;
    for(let j=0;j<size;j++){
      const sx=(j+.5)*scale-.5,left=Math.floor(sx),tx=sx-left;
      const pos=y*size+(mirror?size-1-j:j);
      for(let z=0;z<3;z++){
        const a=(304*top+left)*c+z,b=a+304*c;
        const upper=data[a]*(1-tx)+data[a+c]*tx;
        const lower=data[b]*(1-tx)+data[b+c]*tx;
        x[z*size*size+pos]=(upper*(1-ty)+lower*ty-128)/96;
      }
    }
  }
  x=parcelConvolve(x,size,channels,layers);
  size/=8;
  const candidates=[],area=size*size,unit=304/size;
  for(let i=0;i<area;i++){
    if(x[i]<-1.6)continue;
    const cx=(i%size+.5+x[i+area])*unit,cy=(Math.floor(i/size)+.5+x[i+2*area])*unit;
    const dx=1.5*unit*Math.exp(x[i+3*area]),dy=vertical*unit*Math.exp(x[i+4*area]);
    const l=Math.max(0,Math.round(cx-dx)),t=Math.max(0,Math.round(cy-dy));
    const a=Math.min(304,Math.round(cx+dx))-l,b=Math.min(304,Math.round(cy+dy))-t;
    if(a>=5&&b>=5)candidates.push({x:mirror?304-l-a:l,y:t,w:a,h:b,score:x[i]});
  }
  return candidates;
}

function parcelOverlap(a,b){
  const area=Math.max(0,Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x))*
             Math.max(0,Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y));
  return area/(a.w*a.h+b.w*b.h-area);
}

// Each view may support a carton once. Reserve matches before suppression
// so a large box cannot lend confidence to two neighbouring packages.
function multiScaleParcels(...views){
  const ranked=views.flatMap((boxes,id)=>boxes.map(b=>({...b,id}))).sort((a,b)=>b.score-a.score);
  const combined=[],used=new Set();
  for(const a of ranked){
    if(used.has(a)||a.score< -1.2)continue;
    let mask=1<<a.id,score=a.score,total=1;
    const box={x:a.x,y:a.y,w:a.w,h:a.h};
    for(const b of ranked){
      if(mask&(1<<b.id)||used.has(b)||b.score<=-1||parcelOverlap(a,b)<.4)continue;
      used.add(b);
      mask|=1<<b.id;
      score+=b.score+1+2*(parcelOverlap(a,b)-.65);
      const weight=Math.exp(2*(b.score-a.score));
      total+=weight;
      for(const k of ['x','y','w','h'])box[k]+=weight*b[k];
    }
    used.add(a);
    // A clipped parcel can lose detector confidence. Require independent
    // views and keep the mask check below for every rescued edge box.
    if(score<.8&&(total===1||score<-.45))continue;
    for(const k of ['x','y','w','h'])box[k]=Math.round(box[k]/total);
    box.w=Math.min(box.w,304-box.x);
    box.h=Math.min(box.h,304-box.y);
    if(score<.8&&Math.min(box.x,box.y,304-box.x-box.w,304-box.y-box.h)>2)continue;
    combined.push({...box,score});
  }
  const boxes=[];
  for(const box of combined.sort((a,b)=>b.score-a.score)){
    if(!boxes.some(b=>parcelOverlap(b,box)>.45))boxes.push(box);
  }
  return boxes;
}

// Match at most one prediction from each view. Neighbouring parcels can
// touch, so center proximity alone is insufficient to identify duplicates.
function mergeParcelViews(direct,mirrored){
  const combined=[],used=new Set(),first=new Set(direct);
  const ranked=direct.concat(mirrored).sort((a,b)=>b.score-a.score);
  for(const a of ranked){
    if(used.has(a)||a.score< -1.2)continue;
    const b=ranked.find(b=>first.has(b)!==first.has(a)&&!used.has(b)&&parcelOverlap(a,b)>=.4);
    used.add(a);
    if(!b){
      if(a.score>=.25)combined.push(a);
      continue;
    }
    used.add(b);
    const score=a.score+b.score+1;
    if(score<.25)continue;
    const weight=Math.exp(2*(b.score-a.score));
    const box={score};
    for(const k of ['x','y','w','h'])
      box[k]=Math.round((a[k]+weight*b[k])/(1+weight));
    box.w=Math.min(box.w,304-box.x);
    box.h=Math.min(box.h,304-box.y);
    combined.push(box);
  }
  const boxes=[];
  for(const box of combined.sort((a,b)=>b.score-a.score)){
    if(!boxes.some(b=>parcelOverlap(b,box)>.45))boxes.push(box);
  }
  return boxes;
}

// Keep strong original-view fits. Overlapping scale proposals must not
// inflate the count or shift a confirmed box towards an adjacent parcel.
function reconcileParcelScales(direct,mirrored,small,large,verify){
  const anchors=mergeParcelViews(direct,mirrored).filter(b=>b.score>=.45);
  const extra=multiScaleParcels(direct,mirrored,small,large);
  return anchors.concat(extra.filter(b=>!anchors.some(a=>parcelOverlap(a,b)>.4)&&
    (b.score>=1.19||verify?.(b))));
}

// Compiled from parcel-dot.wat with WABT 1.0.37. The scalar path also supports
// restricted Studio webviews where WebAssembly compilation is disabled.
let parcelVector;
function parcelVectorKernel(){
  if(parcelVector!==undefined)return parcelVector;
  try{
    const code=Uint8Array.from(atob('AGFzbQEAAAABBgFgAn9/AAMCAQAFAwEAAgcQAgZtZW1vcnkCAANkb3QAAArmAQHjAQIEfwV7IABBBnQhAyADIAAgAWxBA3RqIQQgBCABQQN0aiEFA0AgBP0KAwAhByAHIQggByEJIAchCkEAIQIDQCAD/QoDACEGIAcgAv0ABAAgBv3yAf3wASEHIAggAv0ABBAgBv3yAf3wASEIIAkgAv0ABCAgBv3yAf3wASEJIAogAv0ABDAgBv3yAf3wASEKIANBCGohAyACQcAAaiECIAIgAEEGdEkNAAsgBSAH/QsEACAFIAj9CwQQIAUgCf0LBCAgBSAK/QsEMCAEQQhqIQQgBUHAAGohBSABQQFrIgENAAsL'),c=>c.charCodeAt(0));
    const {memory,dot}=new WebAssembly.Instance(new WebAssembly.Module(code)).exports;
    parcelVector={buffer:new Float64Array(memory.buffer),dot};
  }catch{
    parcelVector=null;
  }
  return parcelVector;
}

function parcelConvolve(x,size,channels,layers){
  for(const {stride,k,n,weights,bias,dilation=1} of layers){
    const side=size/stride,plane=side*side,out=new Float32Array(plane*n);
    // Adjacent positions share the same kernel. Preserve the
    // order of accumulation at each output, including padding and dilation.
    const width=channels*k*k,vector=parcelVectorKernel();
    const result=width*(8+n)+n;
    const fast=vector&&n>0&&width>0&&result+8*n<=vector.buffer.length;
    const patch=fast?vector.buffer:new Float32Array(8*width);
    if(fast){
      patch.set(weights,8*width);
      patch.set(bias,result-n);
    }
    const offsets=parcelKernelOffsets(size,stride,k,dilation);
    // A zero before each channel supplies out-of-bounds samples (offset -1).
    const channelSize=size*size;
    const padded=new Float32Array((channelSize+1)*channels);
    for(let z=0;z<channels;z++)
      padded.set(x.subarray(z*channelSize,(z+1)*channelSize),z*(channelSize+1)+1);
    const step=k*k*8;
    for(let j=0;j<plane;j+=8){
      let p=0;
      const start=j*k*k;
      for(let z=0;z<channels;z++){
        const base=z*(channelSize+1)+1;
        for(let l=start;l<start+step;l+=4){
          patch[p++]=padded[base+offsets[l]];
          patch[p++]=padded[base+offsets[l+1]];
          patch[p++]=padded[base+offsets[l+2]];
          patch[p++]=padded[base+offsets[l+3]];
        }
      }
      if(fast){
        vector.dot(width,n);
        const count=Math.min(8,plane-j);
        for(let i=0;i<n;i++)for(let lane=0;lane<count;lane++){
          const v=patch[result+8*i+lane];
          out[i*plane+j+lane]=k===1?v:Math.max(0,v);
        }
        continue;
      }
      let offset=0;
      for(let i=0;i<n;i++){
        let s0=bias[i],s1=s0,s2=s0,s3=s0,s4=s0,s5=s0,s6=s0,s7=s0;
        for(let l=0;l<p;l+=8){
          const v=weights[offset++];
          s0+=patch[l]*v;
          s1+=patch[l+1]*v;
          s2+=patch[l+2]*v;
          s3+=patch[l+3]*v;
          s4+=patch[l+4]*v;
          s5+=patch[l+5]*v;
          s6+=patch[l+6]*v;
          s7+=patch[l+7]*v;
        }
        const idx=i*plane+j;
        out[idx]=k===1?s0:Math.max(0,s0);
        if(j+1<plane)out[idx+1]=k===1?s1:Math.max(0,s1);
        if(j+2<plane)out[idx+2]=k===1?s2:Math.max(0,s2);
        if(j+3<plane)out[idx+3]=k===1?s3:Math.max(0,s3);
        if(j+4<plane)out[idx+4]=k===1?s4:Math.max(0,s4);
        if(j+5<plane)out[idx+5]=k===1?s5:Math.max(0,s5);
        if(j+6<plane)out[idx+6]=k===1?s6:Math.max(0,s6);
        if(j+7<plane)out[idx+7]=k===1?s7:Math.max(0,s7);
      }
    }
    // Retain the workspace, never the last image patch or output activations.
    if(fast){
      patch.fill(0,0,8*width);
      patch.fill(0,result,result+8*n);
    }
    x=out;size=side;channels=n;
  }
  return x;
}

// Only spatial indices are shared. Input pixels and weights are frame-local.
const parcelOffsetCache=new Map();
function parcelKernelOffsets(size,stride,k,dilation){
  const key=[size,stride,k,dilation].join('/');
  if(parcelOffsetCache.has(key))return parcelOffsetCache.get(key);
  const side=size/stride,plane=side*side;
  const offsets=new Int32Array(Math.ceil(plane/8)*8*k*k);
  let p=0;
  for(let j=0;j<plane;j+=8){
    for(let r=0;r<k;r++)for(let col=0;col<k;col++){
      for(let lane=0;lane<8;lane++){
        const y=Math.floor((j+lane)/side)*stride+(r-(k>>1))*dilation;
        const x=(j+lane)%side*stride+(col-(k>>1))*dilation;
        offsets[p++]=y<0||y>=size||x<0||x>=size?-1:y*size+x;
      }
    }
  }
  if(parcelOffsetCache.size>=24)parcelOffsetCache.delete(parcelOffsetCache.keys().next().value);
  parcelOffsetCache.set(key,offsets);
  return offsets;
}
