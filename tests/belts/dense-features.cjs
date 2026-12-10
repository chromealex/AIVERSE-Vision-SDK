const fs=require('node:fs'),path=require('node:path');
const {parcelTexture}=require('../../warehouse/dense-count.js');
const [dir,split]=process.argv.slice(2);
const size=304*304*3,buffer=Buffer.alloc(size);
const fd=fs.openSync(path.join(dir,split+'.rgb'),'r');
const features=[];
for(let i=0;i<fs.fstatSync(fd).size;i+=size){
  if(fs.readSync(fd,buffer,0,size,i)!==size)throw Error('Incomplete frame');
  features.push(parcelTexture(buffer,304,304,3));
}
fs.closeSync(fd);
fs.writeFileSync(path.join(dir,split+'-features.json'),JSON.stringify(features));
