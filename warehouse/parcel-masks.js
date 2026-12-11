// Mask logits are specific to one detection, including the surrounding belt.
// The label raster uses zero for background and box index + 1 for a parcel.
let maskModel;
// Only immutable canvas snapshots created for a single paint opt in.
const parcelFrameCrops=new WeakMap();
function beginParcelMaskFrame(data){
  parcelFrameCrops.set(data,new Map());
}
function parcelMaskCrop(data,w,h,b,c){
  const crops=parcelFrameCrops.get(data);
  if(!crops)return computeParcelMaskCrop(data,w,h,b,c);
  const key=[w,h,c,b.x,b.y,b.w,b.h].join(',');
  const cached=crops.get(key);
  if(cached)return cached;
  const crop=computeParcelMaskCrop(data,w,h,b,c);
  if(crops.size<64)crops.set(key,crop);
  return crop;
}
function computeParcelMaskCrop(data,w,h,b,c){
  const size=24,plane=size*size;
  maskModel??=parcelMaskLayers.map(layer=>({...unpackCluster(layer),stride:1,dilation:layer[0]}));
  const left=b.x-.2*b.w,top=b.y-.2*b.h,dx=1.4*b.w/size,dy=1.4*b.h/size;
  const input=new Float32Array(5*plane);
  for(let i=0;i<plane;i++){
    const u=i%size+.5,v=Math.floor(i/size)+.5;
    const x=Math.min(w-1,Math.max(0,Math.floor(left+u*dx)));
    const y=Math.min(h-1,Math.max(0,Math.floor(top+v*dy)));
    for(let z=0;z<3;z++)input[z*plane+i]=data[(y*w+x)*c+z];
    input[3*plane+i]=Math.abs(u/12-1);
    input[4*plane+i]=Math.abs(v/12-1);
  }
  for(let k=0;k<3*plane;k+=plane){
    let sum=0,sq=0;
    for(let i=k;i<k+plane;i++){sum+=input[i];sq+=input[i]*input[i]}
    const mean=sum/plane,std=Math.sqrt(Math.max(576,sq/plane-mean*mean));
    for(let i=k;i<k+plane;i++)input[i]=(input[i]-mean)/std;
  }
  return {logits:parcelConvolve(input,size,5,maskModel),left,top,dx,dy};
}

// A weak box needs a large, confident foreground core in the 24x24 crop.
function parcelCore(logits){
  let count=0;
  for(const s of logits)if(s>2)count++;
  return count>=176;
}

function parcelMasks(data,w,h,boxes,c=4){
  if(![3,4].includes(c)||data.length!==w*h*c)throw Error('Invalid parcel mask raster');
  const owner=new Uint16Array(w*h),strength=new Float32Array(w*h);
  if(!boxes.length)return owner;
  const field=new Float32Array(w*h);
  const size=24;
  for(let id=0;id<boxes.length;id++){
    const {logits,left,top,dx,dy}=parcelMaskCrop(data,w,h,boxes[id],c);
    const x0=Math.max(0,Math.floor(left)),x1=Math.min(w,Math.ceil(left+size*dx));
    const y0=Math.max(0,Math.floor(top)),y1=Math.min(h,Math.ceil(top+size*dy));
    for(let y=y0;y<y1;y++){
      for(let x=x0;x<x1;x++){
        field[y*w+x]=0;
        const u=(x+.5-left)/dx-.5,v=(y+.5-top)/dy-.5;
        if(u<0||u>=23||v<0||v>=23)continue;
        const i=Math.floor(u),j=Math.floor(v),a=u-i,t=v-j,k=j*size+i;
        const score=(1-t)*((1-a)*logits[k]+a*logits[k+1])+t*((1-a)*logits[k+size]+a*logits[k+size+1]);
        field[y*w+x]=score;
      }
    }
    // Only reconsider the uncertain edge band. Keep each parcel's votes
    // inside its own crop, before assigning a shared pixel to one instance.
    for(let y=y0;y<y1;y++){
      for(let x=x0;x<x1;x++){
        const pixel=y*w+x;
        let score=field[pixel];
        if(!score)continue;
        if(score<0&&score>=-.35){
          let sum=score,mass=1,contrast=0,near=0;
          for(let j=Math.max(y0,y-6);j<=Math.min(y1-1,y+6);j+=2){
            for(let i=Math.max(x0,x-6);i<=Math.min(x1-1,x+6);i+=2){
              const k=j*w+i;
              if(!field[k])continue;
              let d=0;
              for(let z=0;z<3;z++)d+=(data[pixel*c+z]-data[k*c+z])**2;
              if(d>2700)contrast++;
              if(d<900)near++;
              const weight=1/(1+d/900)**2;
              sum+=weight*field[k];mass+=weight;
            }
          }
          if(contrast<8||near<6)continue;
          score=.5*(score+sum/mass);
          if(score<=0)continue;
          // Recovered edge pixels cannot displace an original positive.
          score=score/(1+score);
        }else if(score>0){
          score+=1;
        }
        if(score>strength[pixel]){strength[pixel]=score;owner[pixel]=id+1}
      }
    }
  }
  extendParcelSides(data,w,h,c,boxes,owner);
  cleanParcelFragments(owner,w,boxes.length);
  return owner;
}

function cleanParcelFragments(owner,w,count){
  // Suppress tiny detached flecks only when the same parcel has a much
  // larger connected region. Never discard an isolated small package.
  const seen=new Uint8Array(owner.length),largest=new Uint32Array(count+1),fragments=[];
  for(let i=0;i<owner.length;i++){
    const id=owner[i];
    if(!id||seen[i])continue;
    const queue=[i];seen[i]=1;
    for(let n=0;n<queue.length;n++){
      const p=queue[n],x=p%w;
      for(const q of [p-w,p+w,x?p-1:-1,x<w-1?p+1:-1]){
        if(owner[q]===id&&!seen[q]){seen[q]=1;queue.push(q)}
      }
    }
    largest[id]=Math.max(largest[id],queue.length);
    if(queue.length<=24)fragments.push(queue);
  }
  for(const pixels of fragments){
    if(pixels.length*20<largest[owner[pixels[0]]])for(const i of pixels)owner[i]=0;
  }
}

// When a crop only recognized the lid, recover adjacent high-contrast sides.
// A cluttered rim supplies no reliable background estimate.
function extendParcelSides(data,w,h,c,boxes,owner){
  const area=new Uint32Array(boxes.length+1);
  for(const id of owner)area[id]++;
  for(let id=1;id<=boxes.length;id++){
    const b=boxes[id-1],fill=area[id]/(b.w*b.h);
    if(fill<.2||fill>=.55||Math.min(b.w,b.h)<32)continue;
    const adjacent=boxes.filter(a=>a!==b&&a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h);
    const edge=[];
    for(let i=0;i<24;i++){
      const u=(i+.5)/24;
      for(const [a,t] of [[u,-.12],[u,1.12],[-.12,u],[1.12,u]]){
        const x=Math.floor(b.x+a*b.w),y=Math.floor(b.y+t*b.h);
        if(x>=0&&x<w&&y>=0&&y<h&&!owner[y*w+x])edge.push((y*w+x)*c);
      }
    }
    if(edge.length<64)continue;
    const bg=[0,1,2].map(z=>edge.map(i=>data[i+z]).sort((a,b)=>a-b)[edge.length>>1]);
    const delta=i=>(data[i]-bg[0])**2+(data[i+1]-bg[1])**2+(data[i+2]-bg[2])**2;
    if(edge.filter(i=>delta(i)<1200).length<.6*edge.length)continue;
    const x0=Math.max(0,Math.floor(b.x)),y0=Math.max(0,Math.floor(b.y));
    const x1=Math.min(w,Math.ceil(b.x+b.w)),y1=Math.min(h,Math.ceil(b.y+b.h));
    const queue=[];
    for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++)if(owner[y*w+x]===id)queue.push(y*w+x);
    for(let j=0;j<queue.length;j++){
      const p=queue[j],x=p%w,y=Math.floor(p/w);
      for(const q of [x>x0?p-1:-1,x+1<x1?p+1:-1,y>y0?p-w:-1,y+1<y1?p+w:-1]){
        if(q<0||owner[q]||delta(q*c)<=2700)continue;
        if(adjacent.some(a=>q%w>=a.x&&q%w<a.x+a.w&&Math.floor(q/w)>=a.y&&Math.floor(q/w)<a.y+a.h))continue;
        owner[q]=id;queue.push(q);
      }
    }
  }
}
