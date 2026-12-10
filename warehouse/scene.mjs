import * as T from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';

// Local metres. +Y is up. Fixed props illustrate the warehouse, independent of sample counts.
export function makeWarehouse(){
  const hall=new T.Group();hall.name='AIVERSE • Distribution hall';
  let seed=78334;
  const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
  const pick=a=>a[Math.floor(rand()*a.length)];
  const batches=new Map(), dummy=new T.Object3D();
  const materials={
    concrete:[.54,.09],steel:[.38,.35],paint:[.46,.17],paper:[.87,0],rubber:[.74,.01],
    light:[.4,0],glass:[.2,.1],plastic:[.32,.08], wrap:[.27,.1]
  };
  const navy=0x104879, blue=0x175b93, orange=0xf57519, yellow=0xffbf22,
    dark=0x202832, wood=0xb88e57, silver=0x9ca5ae;
  let rackSection=false;
  function block(x,y,z,w,h,d,c,mat='paint',kind='box',rz=0,rx=0,ry=0){
    const key=kind+'_'+mat;
    if(!batches.has(key))batches.set(key,[]);
    dummy.position.set(x,rackSection?y*.76:y,z);dummy.scale.set(w,rackSection?h*.76:h,d);dummy.rotation.set(rx,ry,rz);dummy.updateMatrix();
    batches.get(key).push([dummy.matrix.clone(),new T.Color(c)]);
  }
  function bar(x,y,z,dx,dy,dz,t,c){
    const len=Math.hypot(dx,dy,dz);
    block(x,y,z,len,t,t,c,'steel','box',Math.asin(dy/len),0,-Math.atan2(dz,dx));
  }
  block(0,-.17,0,54,.34,39,0x828180,'concrete');
  for(let i=-6;i<=6;i++)block(i*4,.001,0,.013,.003,38,0x686967);
  for(let i=-4;i<=4;i++)block(0,.002,i*4,52,.003,.014,0x686967);
  for(const z of [-14.45,-11.65,-7.65,-4.85,-.85,1.95,5.95,8.75,13.1])
    block(0,.008,z,34.35,.009,.073,yellow);
  for(const x of [-17.15,17.15,-20.4,20.4])block(x,.008,0,.075,.009,30,yellow);
  function pallet(x,y,z,w=1.16){
    for(const a of [-1,0,1])block(x+a*w*.4,y+.075,z,.104,.116,1.04,wood,'paper');
    block(x,y+.135,z,w,.049,1.08,0xcaa26d,'paper');
    block(x,y+.014,z,w,.027,1.06,wood,'paper');
  }
  const kraft=[0xbc884e,0xdaa66b,0xc09360,0xe2bb85,0xb58150,0x9e754c,0xe5c494];
  function load(x,y,z){
    pallet(x,y,z);
    const type=rand(), levels=rand()<.52?2:1, span=rand()<.59?2:1;
    const total=.46+rand()*.36;
    const hue=type<.18?pick([0x145497,0x275993,0x21406d]):type<.35?pick([0xc3c5bf,0xe2e1da,0xbdb9b2]):pick(kraft);
    for(let i=0;i<levels;i++)for(let j=0;j<span;j++){
      const W=1.11/span-.014,H=total/levels-.012;
      const X=x+(j-(span-1)/2)*1.11/span,Y=y+.16+(i+.5)*total/levels;
      block(X,Y,z,W,H,.96,hue,type<.18?'plastic':type<.35?'wrap':'paper');
      if(type<.18){
        block(X,Y+H*.4,z,W+.022,.036,.99,0x5880a3,'plastic');
        block(X,Y+H*.2,z+.484,W*.38,.038,.009,navy);
      }else if(type<.35){
        for(const dx of [-.32,.32])block(X+W*dx,Y,z,.017,H+.01,.967,0x737d87);
      }else{
        block(X,Y,z,.047,H+.008,.964,0xe0bb82,'paper');
        if(i===levels-1)block(X,Y+H*.5+.002,z,W,.004,.009,0x886441);
      }
      if(rand()<.64){
        block(X+W*.21,Y,z+.487,.164,.093,.006,0xf3efe4,'paper');
        block(X+W*.21,Y,z+.492,.122,.025,.004,0x56595d,'paper');
      }
    }
  }
  const rows=[-13.05,-6.25,.55,7.35];
  rackSection=true;
  for(const z of rows){
    for(let j=0;j<=13;j++){
      const x=(j-6.5)*2.54;
      for(const dz of [-.62,.62]){
        block(x,1.74,z+dz,.088,3.48,.085,blue,'steel');
        block(x,.075,z+dz,.18,.15,.19,yellow);
        if(j===0||j===13)block(x,.25,z+dz,.14,.5,.15,yellow);
      }
      for(let q=0;q<4;q++)bar(x,.45+q*.82,z,0,.82,(q%2?1:-1)*1.22,.043,silver);
      if(j===13)continue;
      for(let l=0;l<3;l++){
        const y=.09+l*1.14;
        for(const dz of [-.59,.59]){
          block(x+1.27,y,z+dz,2.52,.118,.074,orange,'paint');
          block(x+1.05,y,z+dz+.04,.21,.057,.008,0xf8eed7);
        }
        block(x+1.27,y+.016,z,2.43,.05,1.09,0x586371,'steel');
        for(const off of [.65,1.89])if(rand()>.067)load(x+off,y+.068,z);
      }
    }
    for(const x of [-16.82,16.82]){
      block(x,.15,z,.14,.28,1.85,yellow);
      for(const dz of [-.87,.87])block(x,.3,z+dz,.14,.6,.14,yellow);
      for(let j=-2;j<=2;j++)block(x,.29,z+j*.31,.144,.012,.12,dark);
    }
  }
  rackSection=false;
  // Ribbed insulated panels, clerestory bays, dock doors and safety rails.
  block(0,6.75,-17.2,52,13.5,.22,0x868788,'steel');
  for(let i=-100;i<=100;i++)block(i*.25,6.7,-17.04,.034,13.4,.07,0x9ca5a7,'steel');
  for(let i=-5;i<=5;i++){
    const x=i*4.55;
    block(x,4.8,-16.77,.23,9.6,.39,0x3f454e,'steel');
    block(x,.47,-16.73,.34,.94,.46,yellow);
    if(i===5)continue;
    for(let k=0;k<6;k++){
      const X=x+.56+k*.685;
      block(X,4.99,-16.935,.646,1.37,.092,pick([0xcbdfe6,0xc6d8d1,0xedf2e8]),'glass');
      block(X,4.93,-16.86,.68,.036,.055,0x505c66);
    }
    block(x+2.25,4.24,-16.88,4.23,.09,.16,0x454954);
    block(x+2.25,5.72,-16.88,4.23,.1,.16,0x454954);
    if(i%2===0){
      block(x+.84,1.31,-16.78,.44,.72,.24,0xb52f22);
      block(x+.84,1.37,-16.64,.21,.26,.02,0xf3efe4);
      block(x+.84,2.5,-16.91,.039,1.7,.04,silver);
    }
  }
  for(const x of [-23.8,23.8]){
    const sign=Math.sign(x);
    block(x,6.75,0,.24,13.5,38,0x8c9091,'steel');
    for(let j=-2;j<=2;j++){
      const z=6.9*j;
      block(x-sign*.16,2.67,z,.18,5.34,4.9,dark);
      for(let k=0;k<20;k++)block(x-sign*.26,.16+k*.252,z,.063,.242,4.57,0xb5b8bc,'steel');
      for(const dz of [-1.4,-.46,.46,1.4])block(x-sign*.31,1.6,z+dz,.055,.34,.77,0xebf9ff,'glass');
      for(const dz of [-2.57,2.57]){
        block(x-sign*.44,.5,z+dz,.22,1,.22,yellow);
        block(x-sign*.44,.8,z+dz,.23,.17,.23,dark);
      }
    }
  }
  for(let i=-5;i<=5;i++){
    const x=i*3.85;
    for(const z of [-15.45]){
      block(x,6.45,z,2.6,.14,.24,dark);
      block(x,6.4,z+.07,2.53,.1,.26,0xf8fcff,'light');
    }
    if(i%3!==0){load(x,0,14.45);load(x+1.22,0,14.45);}
  }
  for(const x of [-21.4,21.4]){
    for(let i=0;i<6;i++){
      const z=-14.4+i*5.68;
      for(const dz of [0,1.53])block(x,.48,z+dz,.088,.96,.088,yellow);
      for(const y of [.42,.92])block(x,y,z+.77,.085,.081,1.59,yellow);
      for(const dz of [0,1.53])block(x,.06,z+dz,.24,.12,.17,dark);
    }
  }
  for(const z of [-15.6,12.95]){
    for(let i=-13;i<14;i++){
      block(i*1.52,.012,z,.75,.007,.064,0xf6e6c6);
    }
  }
  for(let j=0;j<7;j++){
    const x=1.5+j*2.35;
    block(x,.017,13.07,.08,.01,2.52,yellow);
    if(j>=2)load(x+1.12,0,13.64);
  }
  for(let i=-3;i<=3;i++){
    const X=i*5.5;
    block(X,6.2,-16.65,5.48,.13,.22,dark);
    block(X,2.36,-16.65,5.48,.052,.11,silver);
    if(i%2!==0){
      block(X,1.08,-16.45,1.1,2.16,.11,0x444f57);
      block(X,1.55,-16.38,.67,.55,.033,0x93abb4);
      block(X+.36,1,-16.33,.16,.045,.05,silver);
    }
  }
  function bot(x,z,bin){
    const rounded=(y,w,h,d,c)=>block(x,y,z,w,h,d,c,'plastic','round');
    rounded(.17,1.24,.25,.83,0x242b33);
    rounded(.375,1.32,.28,.88,0xeef1ed);
    rounded(.523,1.11,.064,.74,0x37414b);
    for(const dz of [-.425,.425]){
      for(const dx of [-.38,.38]){
        block(x+dx,.155,z+dz,.304,.304,.1,0x171c22,'rubber','wheel');
        block(x+dx,.155,z+dz*1.12,.146,.146,.015,silver,'steel','wheel');
      }
      block(x,.335,z+dz,.41,.13,.04,dark);
      block(x,.36,z+dz*1.055,.3,.03,.013,0x17f7f6,'light');
    }
    for(const dx of [-.654,.654]){
      block(x+dx,.39,z,.04,.09,.63,dark);
      block(x+dx,.29,z,.04,.043,.57,0x22f6ee,'light');
      for(const dz of [-.32,.32])block(x+dx*.92,.477,z+dz,.1,.083,.116,orange);
    }
    if(bin){
      rounded(.735,.88,.4,.61,0x1a5da5);
      block(x,.946,z,.91,.047,.65,0x4285c6);
      block(x,.973,z,.81,.016,.54,0x103765);
      for(let k=-2;k<=2;k++)block(x+k*.15,.74,z+.309,.022,.34,.017,0x5088bc);
    }
  }
  [[9,-9.25,0],[-7,-2.8,1],[.1,-2.8,0],[6.3,-2.8,0],[12.2,-2.8,1],[-9.5,4,0],[6.8,4,1]].forEach(args=>bot(args[0],args[1]-1.05,args[2]));
  for(const [key,items] of batches){
    const [kind,mat]=key.split('_'),[roughness,metalness]=materials[mat];
    const g=kind==='round'?new RoundedBoxGeometry(1,1,1,2,.119):kind==='wheel'?new T.CylinderGeometry(.5,.5,1,16).rotateX(Math.PI/2):new T.BoxGeometry();
    const m=new T.MeshStandardMaterial({roughness,metalness});
    if(mat==='glass'||mat==='light'){m.emissive.set(mat==='glass'?0xc9e1eb:0x91f5ff);m.emissiveIntensity=mat==='glass'?.58:.76}
    const objects=new T.InstancedMesh(g,m,items.length);
    objects.name=key;objects.castShadow=mat!=='concrete'&&mat!=='light';objects.receiveShadow=true;
    items.forEach(([matrix,color],i)=>{objects.setMatrixAt(i,matrix);objects.setColorAt(i,color)});
    hall.add(objects);
  }
  return hall;
}
