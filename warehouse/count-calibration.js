// Session-local aggregate count calibration. Never use video pixels, filenames,
// later reviews or a manual count for the timestamp being evaluated.
function calibrateParcels(rows,source,ms,count){
  const earlier=[];
  for(const r of rows){
    if(r.dense&&r.source===source&&r.ms<=ms-1000&&Number.isInteger(r.actual)&&
       r.actual>=0&&r.actual<=24)earlier.push(r);
  }
  earlier.sort((a,b)=>a.ms-b.ms);
  const samples=[];
  for(const r of earlier)
    if(!samples.length||r.ms-samples[samples.length-1].ms>=1000)samples.push(r);
  const n=samples.length;
  if(n<6)return {n,value:null};
  let x=0,y=0;
  for(const r of samples){x+=r.automatic;y+=r.actual}
  x/=n;y/=n;
  let xy=0,xx=0;
  for(const r of samples){
    xy+=(r.automatic-x)*(r.actual-y);
    xx+=(r.automatic-x)**2;
  }
  // Suppress unstable or inverted slopes on short, noisy reviews.
  const slope=Math.max(0,Math.min(1,xy/(xx+12)));
  const value=count===0?0:Math.min(24,Math.max(0,Math.round(y+slope*(count-x))));
  return {n,value};
}
if(typeof module!=='undefined')module.exports={calibrateParcels};
