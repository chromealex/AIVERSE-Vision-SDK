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
  const direct=clusterView(data,w,h,c,false);
  const mirrored=clusterView(data,w,h,c,true);
  return mergeParcelViews(direct,mirrored);
}

function clusterView(data,w,h,c,mirror){
  let size=152,channels=3,x=new Float32Array(size*size*3);
  for(let y=0;y<size;y++)for(let j=0;j<size;j++)for(let z=0;z<3;z++){
    const a=2*(y*w+(mirror?size-1-j:j))*c+z,b=a+w*c;
    x[(z*size+y)*size+j]=(data[a]+data[a+c]+data[b]+data[b+c]-512)/384;
  }
  for(const {stride,k,n,weights,bias} of clusterModel){
    const side=size/stride,plane=side*side,out=new Float32Array(plane*n);
    const patch=new Float32Array(channels*k*k);
    for(let y=0;y<side;y++)for(let j=0;j<side;j++){
      let p=0;
      for(let z=0;z<channels;z++)for(let r=0;r<k;r++)for(let col=0;col<k;col++){
        const a=y*stride+r-(k>>1),b=j*stride+col-(k>>1);
        patch[p++]=a<0||b<0||a>=size||b>=size?0:x[(z*size+a)*size+b];
      }
      for(let i=0,offset=0;i<n;i++){
        let s=bias[i];
        for(let l=0;l<p;l++)s+=weights[offset++]*patch[l];
        out[i*plane+y*side+j]=k===1?s:Math.max(0,s);
      }
    }
    x=out;size=side;channels=n;
  }
  const candidates=[],area=size*size;
  for(let i=0;i<area;i++){
    if(x[i]<-1.6)continue;
    const cx=(i%size+.5+x[i+area])*16,cy=(Math.floor(i/size)+.5+x[i+2*area])*16;
    const dx=24*Math.exp(x[i+3*area]),dy=24*Math.exp(x[i+4*area]);
    const l=Math.max(0,Math.round(cx-dx)),t=Math.max(0,Math.round(cy-dy));
    const a=Math.min(w,Math.round(cx+dx))-l,b=Math.min(h,Math.round(cy+dy))-t;
    if(a>=5&&b>=5)candidates.push({x:mirror?w-l-a:l,y:t,w:a,h:b,score:x[i]});
  }
  return candidates;
}

function parcelOverlap(a,b){
  const area=Math.max(0,Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x))*
             Math.max(0,Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y));
  return area/(a.w*a.h+b.w*b.h-area);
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
