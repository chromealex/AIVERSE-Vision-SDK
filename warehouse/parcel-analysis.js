// Each row corresponds to one presentation timestamp, including empty frames.
function parcelAnalysis(data,hash){
  const {format,sha256,us,frames}=data;
  if(format!=='parcel-304-v1'||sha256!==hash||!Array.isArray(us)||!Array.isArray(frames)||
     !us.length||us[0]!==0||us.length!==frames.length||
     us.some((t,i)=>!Number.isSafeInteger(t)||(i&&t<=us[i-1]))||
     frames.some(row=>!Array.isArray(row)||row.length>1024||row.some(b=>
       !Array.isArray(b)||b.length!==4||!b.every(Number.isInteger)||
       b[0]<0||b[1]<0||b[2]<1||b[3]<1||b[0]+b[2]>304||b[1]+b[3]>304)))
    throw Error('Invalid parcel analysis');
  const row=i=>frames[i].map(([x,y,w,h])=>({x,y,w,h}));
  let previous=-1;
  function read(time,visit){
    const stamp=Math.round(time*1e6);
    let lo=0,hi=us.length;
    while(lo+1<hi){
      const mid=(lo+hi)>>1;
      if(us[mid]<=stamp)lo=mid;else hi=mid;
    }
    if(!visit)return row(lo);
    // Display callbacks may skip decoded frames. Only advance a continuous run.
    if(previous>=0)for(let i=previous+1;i<lo;i++)visit(row(i),us[i]/1000);
    previous=lo;
    return visit(row(lo),us[lo]/1000);
  }
  read.reset=()=>{previous=-1};
  return read;
}
if(typeof module!=='undefined')module.exports={parcelAnalysis};
