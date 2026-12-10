// Run the same offline JavaScript as the panel, including quantized weights.
const fs=require('node:fs'),path=require('node:path');
const src=['dense-count','cluster-weights','cluster-boxes'].map(name=>
  fs.readFileSync(path.join(__dirname,'../../warehouse',name+'.js'),'utf8')).join('\n');
module.exports={beltParcels:new Function('module',src+'\nreturn clusterParcels;')(undefined)};
