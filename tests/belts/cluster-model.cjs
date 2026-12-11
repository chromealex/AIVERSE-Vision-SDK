// Run the same offline JavaScript as the panel, including quantized weights.
const fs=require('node:fs'),path=require('node:path');
const src=['dense-count','cluster-weights','cluster-boxes','mask-weights','parcel-masks','parcel-callouts'].map(name=>
  fs.readFileSync(path.join(__dirname,'../../warehouse',name+'.js'),'utf8')).join('\n');
module.exports=new Function('module',src+'\nreturn {beltParcels:clusterParcels,parcelMasks,cartonFaces,parcelMaskCrop,beginParcelMaskFrame};')(undefined);
