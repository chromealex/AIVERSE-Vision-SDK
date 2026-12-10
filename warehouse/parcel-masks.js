// Mask logits are specific to one detection, including the surrounding belt.
// The label raster uses zero for background and box index + 1 for a parcel.
let maskModel;
function parcelMasks(data,w,h,boxes,c=4){
  if(![3,4].includes(c)||data.length!==w*h*c)throw Error('Invalid parcel mask raster');
  const owner=new Uint16Array(w*h),strength=new Float32Array(w*h);
  if(!boxes.length)return owner;
  maskModel??=parcelMaskLayers.map(layer=>({...unpackCluster(layer),stride:1,dilation:layer[0]}));
  const size=24,plane=size*size;
  for(let id=0;id<boxes.length;id++){
    const b=boxes[id],left=b.x-.2*b.w,top=b.y-.2*b.h,dx=1.4*b.w/size,dy=1.4*b.h/size;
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
    const logits=parcelConvolve(input,size,5,maskModel);
    for(let y=Math.max(0,Math.floor(top));y<Math.min(h,top+size*dy);y++){
      for(let x=Math.max(0,Math.floor(left));x<Math.min(w,left+size*dx);x++){
        const u=(x+.5-left)/dx-.5,v=(y+.5-top)/dy-.5;
        if(u<0||u>=23||v<0||v>=23)continue;
        const i=Math.floor(u),j=Math.floor(v),a=u-i,t=v-j,k=j*size+i;
        const score=(1-t)*((1-a)*logits[k]+a*logits[k+1])+t*((1-a)*logits[k+size]+a*logits[k+size+1]);
        const pixel=y*w+x;
        if(score>strength[pixel]){strength[pixel]=score;owner[pixel]=id+1}
      }
    }
  }
  return owner;
}
