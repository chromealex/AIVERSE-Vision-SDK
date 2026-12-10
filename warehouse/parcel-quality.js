// Local appearance and independent centre votes. No camera or absolute position inputs.
function parcelQualityFeatures(data,c,b,candidates){
  const votes=[];
  for(const a of candidates){
    if(a===b)continue;
    const iou=parcelOverlap(a,b);
    if(iou>.25)votes.push([a.score,iou]);
  }
  votes.sort((a,b)=>b[0]-a[0]);
  const features=[b.score,Math.log(b.w),Math.log(b.h),Math.log(b.w/b.h),
    Math.min(b.x,b.y,304-b.x-b.w,304-b.y-b.h)<2?1:0,votes.length];
  for(let i=0;i<3;i++)features.push(...(votes[i]||[-2,0]));
  const side=16,values=new Float32Array(side*side*3);
  for(let j=0;j<side;j++){
    const y=Math.min(303,Math.max(0,Math.floor(b.y+((j+.5)/12-.1666666667)*b.h)));
    for(let i=0;i<side;i++){
      const x=Math.min(303,Math.max(0,Math.floor(b.x+((i+.5)/12-.1666666667)*b.w)));
      const k=(y*304+x)*c,p=(j*side+i)*3;
      values[p]=(data[k]+2*data[k+1]+data[k+2])/4;
      values[p+1]=data[k+2]-data[k];
      values[p+2]=data[k+1]-(data[k]+data[k+2])/2;
    }
  }
  for(let z=0;z<3;z++){
    const sums=new Float64Array(4),square=new Float64Array(4);
    let dx=0,dy=0,outer=0,inner=0;
    for(let j=0;j<side;j++)for(let i=0;i<side;i++){
      const d=Math.min(i,j,15-i,15-j),ring=d<=1?0:d<=2?1:d<=4?2:3;
      const k=(j*side+i)*3+z,v=values[k];
      sums[ring]+=v;square[ring]+=v*v;
      if(d>=3&&d<=5){dx+=Math.abs(values[k+3]-v);dy+=Math.abs(values[k+48]-v)}
      if(d===1||d===2){
        const q=d===1?1:-1;
        const u=(i===d?1:i===15-d?-1:0)+(j===d?16:j===15-d?-16:0);
        const delta=Math.abs(values[k+3*q*u]-v);
        if(d===1)outer+=delta;else inner+=delta;
      }
    }
    const sizes=[112,44,64,36];
    for(let r=0;r<4;r++){
      const mean=sums[r]/sizes[r];
      features.push(mean,Math.sqrt(Math.max(0,square[r]/sizes[r]-mean*mean)));
    }
    features.push(dx,dy,outer,inner,Math.abs(sums[0]/112-sums[3]/36));
  }
  return features;
}
function parcelQualityScore(features,model=parcelQualityModel){
  let x=features.map((v,i)=>Math.min(5,Math.max(-5,(v-model.mean[i])/model.scale[i])));
  for(const [weights,bias] of model.layers){
    const out=[];
    let k=0;
    for(let s of bias){
      for(const value of x)s+=weights[k++]*value;
      out.push(bias.length===1?s:Math.max(0,s));
    }
    x=out;
  }
  return x[0];
}
