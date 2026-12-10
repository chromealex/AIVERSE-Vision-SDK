// Fixed conveyor profiles. Input is a 540 x 304 RGBA still, independent of time.
function beltParcels(data,profile){
  const sick=profile==='SICK',fan=profile==='Fanuc';
  if(!sick&&!fan&&profile!=='SLAM')throw Error('Unknown belt profile');
  const start=sick?167:fan?95:54, end=sick?391:fan?224:540;
  const boxes=[];
  let left=-1,right,top,bottom,area,columns;
  function flush(){
    if(left<0)return;
    const w=right-left+1,h=bottom-top+1;
    // The bright diagonal links between trays span the full belt depth.
    const third=Math.max(1,Math.floor(columns.length/3));
    const avg=arr=>arr.reduce((v,n)=>v+n,0)/arr.length;
    const divider=sick&&Math.abs(avg(columns.slice(0,third))-avg(columns.slice(-third)))>8;
    if(!divider&&w>=(sick?15:fan?15:14)&&h>=5&&area>=(sick?145:fan?74:90)){
      const mid=(left+right)/2;
      const state=mid>(sick?307:fan?183:346)?0:mid>(sick?226:fan?141:178)?1:2;
      boxes.push({x:left-4,y:top-4,w:w+8,h:h+8,state});
    }
    left=-1;
  }
  for(let x=start;x<end;x++){
    const belt=sick?230:fan?211-.06*(x-140):215+.155*x;
    let a=304,b=0,hits=0,baseHits=0;
    const low=Math.floor(belt-(sick?14:fan?14:39));
    const high=Math.min(303,Math.round(belt+(sick?14:fan?12:9)));
    for(let y=low;y<=high;y++){
      const index=(y*540+x)*4,r=data[index],g=data[index+1],blue=data[index+2];
      let ok;
      if(sick){
        const paper=r>184&&g>83&&blue>58&&r-g>27&&r-blue>15&&g>blue*.72;
        const violet=x<298&&blue>114&&blue>g+43&&r>135&&r<230;
        const pinkSide=x<213&&r>177&&g<92&&blue>61&&blue<166;
        ok=paper||violet||pinkSide;
      }else if(fan){
        ok=r>181&&g>165&&blue>130&&r>blue-30&&r-g<49;
      }else{
        const kraft=r>115&&g>85&&blue>55&&r-g>8&&r-g<56&&g-blue>5&&g-blue<49;
        const blueWrap=blue>125&&blue-r>63&&blue-g>29&&y>belt-17;
        const mailer=y>belt-10&&r>145&&g>144&&blue>143&&Math.max(r,g,blue)-Math.min(r,g,blue)<30;
        ok=kraft||blueWrap||mailer;
      }
      if(ok){
        if(y>=belt-(sick?8:fan?9:7)&&y<=belt+6)baseHits++;
        if(y-b>4){a=y;hits=0}
        b=y;hits++
      }
    }
    if(hits>=(sick?7:4)&&baseHits>=3&&b>=belt-(sick?8:fan?10:7)){
      if(left<0){left=x;top=a;bottom=b;area=0;columns=[]}
      columns.push((a+b)/2);top=Math.min(top,a);bottom=Math.max(bottom,b);area+=hits;right=x;
    }else if(left>=0&&x-right>(sick?3:fan?3:5))flush();
  }
  flush();
  return boxes;
}
if(typeof module!=='undefined')module.exports={beltParcels};
