const test=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const read=file=>fs.readFileSync(path.join(__dirname,'..',file),'utf8').replaceAll('\r\n','\n')
test('Both offline panels preserve the parcel trees and parse all inline scripts',()=>{
 const source=read('warehouse/parcels.js').match(/const parcelTrees=(\[.*\]);/)[1]
 for(const file of ['warehouse.html','Warehouse-3D.html']){
  const html=read(file)
  assert(Buffer.byteLength(html)<=1048576)
  assert.equal(html.split('id="dsCategory"').length,2)
  for(const [,script] of html.matchAll(/<script>([\s\S]*?)<\/script>/g))new Function(script)
  const code=html.match(/const parcelTrees=\(\(\)=>\{[\s\S]*?\}\)\(\);/)[0]
  assert.deepEqual(new Function(code+'return parcelTrees')(),JSON.parse(source))
 }
})
