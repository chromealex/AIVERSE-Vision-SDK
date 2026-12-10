// Offline JSON input from an RGB-D station and a belt motion sensor.
const {readFileSync}=require('node:fs');
const {calibrateParcelDimensions,measureParcelDimensions}=require('../warehouse/parcel-dimensions.js');
const {inspectSilhouette,beltMonitor}=require('../warehouse/parcel-inspection.js');
function inspect({view,board,check,parcels=[],motion=[],settings}){
  const cal=calibrateParcelDimensions(view,board,check);
  const monitor=beltMonitor(settings);
  const events=motion.map(({ms,occupied,speed})=>monitor(ms,occupied,speed)).filter(Boolean);
  return {events,parcels:parcels.map(({sample,mask},index)=>{
    const dimensions=cal.ok?measureParcelDimensions(cal.calibration,sample):cal;
    let shape={status:'unknown',reason:'no-mask'};
    if(mask){
      const {reference,observed,width,height}=mask;
      if(![reference,observed].every(s=>typeof s==='string'&&/^[01]+$/.test(s)))
        throw new TypeError('Expected binary strings');
      shape=inspectSilhouette(Uint8Array.from(reference,Number),Uint8Array.from(observed,Number),width,height,mask);
    }
    return {index,dimensions,shape};
  })};
}
if(require.main===module)console.log(JSON.stringify(inspect(JSON.parse(readFileSync(process.argv[2],'utf8'))),null,2));
module.exports=inspect;
