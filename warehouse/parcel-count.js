// Alternate aggregate for a paused conveyor frame. Never replace the visible
// boxes or adjust the video. A dark belt can also be correctly exposed.
function parcelLightCount(rgb, w, h, channels, originalCount) {
  if (![3,4].includes(channels) || !w || !h || rgb.length!==w*h*channels)
    throw Error('Invalid conveyor sample');
  const bins=new Uint32Array(256);
  for(let i=0;i<rgb.length;i+=channels)
    bins[(rgb[i]+2*rgb[i+1]+rgb[i+2])>>2]++;
  let total=0;
  const light=bins.findIndex(n=>(total+=n)>=w*h*.98);
  const gain=light===0?1:light<180?Math.min(1.45,220/light):light>=250?.8:1;
  if(gain===1)return originalCount;
  const copy=new Uint8ClampedArray(rgb);
  for(let i=0;i<rgb.length;i+=channels)
    for(let c=0;c<3;c++)copy[i+c]=Math.round(rgb[i+c]*gain);
  return beltParcels(copy,w,h,channels).length;
}
if(typeof module!=='undefined'){
  var {beltParcels}=require('./parcels.js');
  module.exports={parcelLightCount};
}
