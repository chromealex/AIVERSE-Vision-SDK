import {floorPng} from './floor-png.mjs';
import {makeRoof,fixtures} from './roof.mjs';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import * as T from 'three';
import {writeFileSync} from 'node:fs';
import {makeWarehouse} from './scene.mjs';
// Bake transforms and colors so GLB readers need no GPU instancing extension.
globalThis.FileReader=class { async readAsArrayBuffer(blob){this.result=await blob.arrayBuffer();this.onloadend()} };
const source=makeWarehouse(),scene=new T.Group();
scene.name='AIVERSE Warehouse';
const covering=new T.Group();covering.name='Roof';
scene.add(covering);
const roof=makeRoof();
for(const batch of [...source.children,...roof.children]){
  const parts=[],matrix=new T.Matrix4(),color=new T.Color();
  for(let i=0;i<batch.count;i++){
    batch.getMatrixAt(i,matrix);if(batch.instanceColor)batch.getColorAt(i,color);else color.set(0xffffff);
    const g=batch.geometry.clone().applyMatrix4(matrix);
    const attr=new T.Float32BufferAttribute(new Float32Array(g.attributes.position.count*3),3);
    for(let j=0;j<attr.count;j++)attr.setXYZ(j,color.r,color.g,color.b);
    g.setAttribute('color',attr);parts.push(g);
  }
  batch.material.vertexColors=true;
  const mesh=new T.Mesh(mergeGeometries(parts),batch.material);
  mesh.name=batch.name;
  if(batch.name==='box_concrete')batch.material.name='Painted concrete';
  (batch.parent===roof?covering:scene).add(mesh);
}
scene.updateMatrixWorld(true);
const exporter=new GLTFExporter();
exporter.register(writer=>({
  async writeMaterialAsync(material,def){
    if(material.name!=='Painted concrete')return;
    const json=writer.json;
    const bufferView=await writer.processBufferViewImage(new Blob([floorPng()],{type:'image/png'}));
    const source=(json.images??=[]).push({bufferView,mimeType:'image/png',name:'Floor and lane paint'})-1;
    const sampler=(json.samplers??=[]).push({minFilter:9987,magFilter:9729,wrapS:33071,wrapT:33071})-1;
    const index=(json.textures??=[]).push({sampler,source})-1;
    def.pbrMetallicRoughness.baseColorTexture={index};
  }
}));
for(const [x,y,z] of fixtures){
  const light=new T.SpotLight(0xfff8ec,96,21,1.02,.52,2);
  light.position.set(x,y,z);
  light.target.position.set(0,0,-1);
  light.add(light.target);
  light.rotation.x=-Math.PI/2;
  scene.add(light);
}
const glb=await exporter.parseAsync(scene,{binary:true});
writeFileSync('AIVERSE-Warehouse.glb',new Uint8Array(glb));
console.log('GLB bytes',glb.byteLength,'instances',source.children.reduce((sum,c)=>sum+c.count,0));
