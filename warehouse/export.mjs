import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import * as T from 'three';
import {writeFileSync} from 'node:fs';
import {makeWarehouse} from './scene.mjs';
// Bake transforms and colors so GLB readers need no GPU instancing extension.
globalThis.FileReader=class { async readAsArrayBuffer(blob){this.result=await blob.arrayBuffer();this.onloadend()} };
const source=makeWarehouse(),scene=new T.Group();
scene.name='AIVERSE Warehouse';
for(const batch of source.children){
  const parts=[],matrix=new T.Matrix4(),color=new T.Color();
  for(let i=0;i<batch.count;i++){
    batch.getMatrixAt(i,matrix);batch.getColorAt(i,color);
    const g=batch.geometry.clone().applyMatrix4(matrix);
    const attr=new T.Float32BufferAttribute(new Float32Array(g.attributes.position.count*3),3);
    for(let j=0;j<attr.count;j++)attr.setXYZ(j,color.r,color.g,color.b);
    g.setAttribute('color',attr);parts.push(g);
  }
  batch.material.vertexColors=true;
  const mesh=new T.Mesh(mergeGeometries(parts),batch.material);
  mesh.name=batch.name;scene.add(mesh);
}
scene.updateMatrixWorld(true);
const glb=await new GLTFExporter().parseAsync(scene,{binary:true});
writeFileSync('AIVERSE-Warehouse.glb',new Uint8Array(glb));
console.log('GLB bytes',glb.byteLength,'instances',source.children.reduce((sum,c)=>sum+c.count,0));
