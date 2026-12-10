import * as T from 'three';
export const fixtures=[-10.2,-3.35,3.35,10.3].flatMap(z=>[-12,0,12].map(x=>[x,8.48,z]));
export function makeRoof(){
  const root=new T.Group();
  root.name='Roof and suspended luminaires';
  const batches=new Map(),tmp=new T.Object3D();
  function beam(mat,x,y,z,w,h,d,angle=0){
    if(!batches.has(mat))batches.set(mat,[]);
    tmp.position.set(x,y,z);tmp.scale.set(w,h,d);tmp.rotation.set(0,0,angle);tmp.updateMatrix();
    batches.get(mat).push(tmp.matrix.clone());
  }
  beam('deck',0,10.59,0,48.2,.23,38.8);
  for(let j=-50;j<=50;j++)beam('rib',j*.476,10.413,0,.068,.126,38.8);
  for(let j=-3;j<=3;j++){
    const z=j*5.7;
    for(const y of [9.07,10.23])beam('steel',0,y,z,47.6,.15,.19);
    for(let i=0;i<24;i++){
      const pitch=47.6/24;
      beam('steel',-23.8+(i+.5)*pitch,9.65,z,Math.hypot(pitch,1.16),.075,.09,Math.atan2((i%2?1:-1)*1.16,pitch));
      if(i%2===0)beam('steel',-23.8+i*pitch,9.65,z,.1,1.16,.11);
    }
    beam('pipe',0,8.985,z+.26,47.6,.085,.085);
  }
  for(const x of [-18,-12,-6,0,6,12,18])beam('steel',x,9.24,0,.094,.12,38);
  for(const [x,y,z] of fixtures){
    for(const dx of [-1,1])beam('cable',x+dx,y+.86,z,.023,1.49,.023);
    beam('housing',x,y+.18,z,2.86,.19,.56);
    for(const dz of [-.141,.141])beam('led',x,y+.064,z+dz,2.71,.053,.204);
    for(const dx of [-1.4,1.4])beam('steel',x+dx,y+.127,z,.058,.184,.59);
  }
  const palette={deck:0x9ca5af,rib:0x7d8b98,steel:0x384454,pipe:0x9f4334,cable:0x292f39,housing:0x535f68,led:0xe9f3ff};
  for(const [key,items] of batches){
    const material=new T.MeshStandardMaterial({color:palette[key],roughness:.48,metalness:key==='led'?0:.18});
    if(key==='led'){material.emissive.set(0xfff8ea);material.emissiveIntensity=2.2}
    const batch=new T.InstancedMesh(new T.BoxGeometry(),material,items.length);
    batch.name='roof_'+key;batch.castShadow=key!=='led';batch.receiveShadow=true;
    items.forEach((v,i)=>batch.setMatrixAt(i,v));
    root.add(batch);
  }
  return root;
}
