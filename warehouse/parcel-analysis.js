// Each row corresponds to one presentation timestamp, including empty frames.
function parcelAnalysis(data,hash){
  const {format,sha256,us,frames}=data;
  if(format!=='parcel-304-v1'||sha256!==hash||!Array.isArray(us)||!Array.isArray(frames)||
     !us.length||us[0]<0||us.length!==frames.length||
     us.some((t,i)=>!Number.isSafeInteger(t)||(i&&t<=us[i-1]))||
     frames.some(row=>!Array.isArray(row)||row.length>1024||row.some(b=>
       !Array.isArray(b)||b.length!==4||!b.every(Number.isInteger)||
       b[0]<0||b[1]<0||b[2]<1||b[3]<1||b[0]+b[2]>304||b[1]+b[3]>304)))
    throw Error('Invalid parcel analysis');
  const masks=data.masks;
  if(masks!==undefined){
    if(!Array.isArray(masks)||masks.length!==frames.length)throw Error('Invalid mask timeline');
    const occupied=new Uint8Array(304*304);
    for(const [i,items] of masks.entries()){
      if(!Array.isArray(items)||items.length!==frames[i].length)throw Error('Missing instance masks');
      if(!items.length)continue;
      occupied.fill(0);
      for(const [j,runs] of items.entries()){
        const [x,y,w,h]=frames[i][j];
        if(!Array.isArray(runs)||runs.length%2)throw Error('Invalid mask runs');
        let previousEnd=0;
        for(let k=0;k<runs.length;k+=2){
          const start=runs[k],length=runs[k+1],column=start%304,row=Math.floor(start/304);
          if(!Number.isInteger(start)||!Number.isInteger(length)||length<=0||start<previousEnd||
             row<y||row>=y+h||column<x||column+length>x+w)throw Error('Mask outside its box');
          previousEnd=start+length;
          for(let pos=start;pos<previousEnd;pos++){
            if(occupied[pos])throw Error('Overlapping instance masks');
            occupied[pos]=1;
          }
        }
      }
    }
  }
  const row=i=>frames[i].map(([x,y,w,h],j)=>masks?{x,y,w,h,runs:masks[i][j]}:{x,y,w,h});
  let previous=null;
  function read(time,visit){
    const stamp=Math.round(time*1e6);
    if(stamp<us[0]){
      if(!visit)return [];
      previous=-1;
      return visit([],stamp/1000);
    }
    let lo=0,hi=us.length;
    while(lo+1<hi){
      const mid=(lo+hi)>>1;
      if(us[mid]<=stamp)lo=mid;else hi=mid;
    }
    if(!visit)return row(lo);
    // Display callbacks may skip decoded frames. Only advance a continuous run.
    if(previous!==null)for(let i=previous+1;i<lo;i++)visit(row(i),us[i]/1000);
    previous=lo;
    return visit(row(lo),us[lo]/1000);
  }
  read.method=masks?'instance-masks':'dino';
  read.reset=()=>{previous=null};
  return read;
}
function analysisMaskOwners(boxes){
  const owners=new Uint16Array(304*304);
  boxes.forEach(({runs},i)=>{
    for(let k=0;k<runs.length;k+=2)owners.fill(i+1,runs[k],runs[k]+runs[k+1]);
  });
  return owners;
}
if(typeof module!=='undefined')module.exports={parcelAnalysis,analysisMaskOwners};
