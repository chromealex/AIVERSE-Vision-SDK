// Use the same quantized model and suppression as the Studio panel.
const fs=require('node:fs'),path=require('node:path');
const src=['dense-count','cluster-weights','cluster-boxes','mask-weights','parcel-masks','dense-parcel-weights','parcel-quality-weights','carton-patch-weights','parcel-quality','dense-parcels'].map(name=>
  fs.readFileSync(path.join(__dirname,'../../warehouse',name+'.js'),'utf8')).join('\n');
module.exports=new Function('module',src+'\nreturn {beltParcels:denseParcelBoxes,multiSizeParcelBoxes,denseParcelCandidates,denseParcelSelect,parcelMasks,restoreCartonPatches,consistentCartonPatch,printedPatchAgreement,cartonPatchScore,stableCartonMask};')(undefined);
