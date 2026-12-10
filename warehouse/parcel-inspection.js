// Compare two registered binary silhouettes in the same rectified parcel plane.
// A mismatch is a reason for inspection, not proof of damage.
function inspectSilhouette(reference, observed, width, height, {occluded=false, clipped=false}={}){
  if(![width,height].every(x=>Number.isSafeInteger(x)&&x>=8) ||
    ![reference,observed].every(m=>m instanceof Uint8Array && m.length===width*height))
    throw new TypeError('Expected aligned binary masks');
  if(occluded||clipped)return {status:'unknown',reason:'incomplete-view'};
  let area=0,seen=0,missing=0,extra=0;
  for(let i=0;i<reference.length;i++){
    if(reference[i]>1||observed[i]>1)throw new TypeError('Expected binary values');
    area+=reference[i];seen+=observed[i];
    if(reference[i]===observed[i])continue;
    // Ignore isolated pixels and one-pixel registration errors along edges.
    const x=i%width;
    if(!x||x===width-1||i<width||i>=reference.length-width)continue;
    const mask=reference[i]?reference:observed;
    if(mask[i-1]&&mask[i+1]&&mask[i-width]&&mask[i+width]){
      if(reference[i])missing++;else extra++;
    }
  }
  if(area<64||seen<64)return {status:'unknown',reason:'insufficient-mask'};
  const loss=missing/area,gain=extra/area;
  return {status:Math.max(loss,gain)>=.03?'review':'within-tolerance',loss,gain};
}

// Input is an aggregate foreground motion measurement for a loaded belt.
// Emit one event per continuous pause. A gap cannot confirm a pause.
function beltMonitor({pauseMs=2000,maxGapMs=500,minSpeed=2}={}){
  if(![pauseMs,maxGapMs,minSpeed].every(x=>Number.isFinite(x)&&x>0))
    throw new RangeError('Invalid belt settings');
  let last=null,start=null,sent=false;
  return function sample(ms,occupied,pixelsPerSecond){
    if(!Number.isFinite(ms)||ms<0||(last!==null&&ms<=last))throw new RangeError('Non-monotonic time');
    if(last!==null&&ms-last>maxGapMs){start=null;sent=false;}
    last=ms;
    if(occupied!==true||!Number.isFinite(pixelsPerSecond)||Math.abs(pixelsPerSecond)>=minSpeed){
      start=null;sent=false;return null;
    }
    start??=ms;
    if(sent||ms-start<pauseMs)return null;
    sent=true;
    return {type:'possible-belt-stop',sinceMs:start,atMs:ms};
  };
}
if(typeof module!=='undefined')module.exports={inspectSilhouette,beltMonitor};
