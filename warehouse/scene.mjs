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
    concrete:[.74,0],steel:[.38,.35],paint:[.46,.17],paper:[.87,0],rubber:[.74,.01],
    film:[.26,.025],tape:[.38,.03],label:[.69,.02],wood:[.79,0],carton:[.81,.01],light:[.4,0],glass:[.2,.1],plastic:[.32,.08], wrap:[.27,.1]
  };
  const navy=0x104879, blue=0x0d4783, orange=0xea670d, yellow=0xffbf22,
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
  block(0,-.17,0,54,.34,39,0xffffff,'concrete');
  function pallet(x,y,z,w=1.16){
    for(const a of [-1,0,1])block(x+a*w*.4,y+.075,z,.104,.116,1.04,wood,'paper');
    for(let j=-2;j<=2;j++)block(x,y+.135,z+j*.22,w,.049,.18,j%2?0xcda674:0xad804f,'wood');
    block(x,y+.014,z,w,.027,1.06,wood,'paper');
  }
  const kraft=[0xbc884e,0xdaa66b,0xc09360,0xe2bb85,0xb58150,0x9e754c,0xe5c494];
  function load(x,y,z){
    pallet(x,y,z);
    const type=rand(), levels=rand()<.61?2:1, span=rand()<.22?3:rand()<.64?2:1;
    const total=.48+rand()*.41;
    const hue=type<.14?pick([0x145497,0x275993,0x21406d]):type<.38?pick([0xb4bdc4,0xd1cdc0,0x827d78,0xb8ab96]):pick(kraft);
    const depth=type>.38 && rand()<.57 ? 2 : 1;
    for(let i=0;i<levels;i++)for(let j=0;j<span;j++)for(let k=0;k<depth;k++){
      const W=1.11/span-.014,H=total/levels-.012,D=.999/depth-.018;
      const X=x+(j-(span-1)/2)*1.11/span,Y=y+.16+(i+.5)*total/levels,Z=z+(k-(depth-1)/2)*.999/depth;
      const material=type<.14?'plastic':type<.38?'wrap':'carton';
      const tint=new T.Color(hue).multiplyScalar(.8+rand()*.31);
      block(X,Y,Z,W,H,D,tint,material);
      if(type<.14){
        block(X,Y+H*.4,Z,W+.022,.036,D+.022,0x5880a3,'plastic');
        block(X,Y+H*.2,Z+D/2+.004,W*.38,.038,.009,navy);
        for(const a of [-.39,-.16,.16,.39])block(X+a*W,Y,Z+D/2,.017,H*.85,.024,0x3664a3,'plastic');
        if(i===levels-1)block(X,Y+H*.5+.002,Z,W*.87,.009,D*.89,0x173b6f);
      }else if(type>.38){
        block(X,Y,Z,.052,H+.005,D+.005,0xd1a878,'tape');
        if(i===levels-1 && W>.5){
          for(const edge of [-1,1])block(X,Y+H*.5+.0025,Z+edge*(D*.5-.033),W-.009,.003,.017,0xcca466,'tape');
        }
        if(i===levels-1)block(X,Y+H*.5+.004,Z,.006,.003,D,0x815b3a);
      }
      if(k===depth-1 && rand()<.78)
        block(X+W*.15,Y,Z+D/2+.006,.16,Math.min(.104,H*.5),.008,0xece9df,'label');
      if(i===levels-1 && rand()<.43)
        block(X-W*.18,Y+H*.5+.007,Z+D*.12,.147,.009,.104,0xefe9dc,'label');
    }
    if(type>=.14 && type<.38){
      // A stretched translucent skin surrounds the whole pallet of packaged goods.
      block(x,y+.16+total*.5,z,1.133,total+.023,1.018,0xf6f9ff,'film','skin');
    }
    if(type<.38 || rand()<.27){
      const band=type<.14?0x87a5ba:pick([0x484f56,0xe8e7db,0xd8d9ca]);
      for(const dx of [-.355,.355])block(x+dx,y+.16+total/2,z,.023,total+.026,1.007,band,'plastic');
      if(type<.38)block(x,y+.16+total*.44,z,1.122,.027,1.014,band,'plastic');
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
      for(let q=0;q<4;q++)bar(x,.45+q*.82,z,0,.82*.76,(q%2?1:-1)*1.22,.058,silver);
      for(const dz of [-.62,.62])for(const y of [.15,1.29,2.43]){
        block(x,y,z+dz,.126,.19,.102,orange);
        block(x,y,z+dz+Math.sign(dz)*.055,.046,.054,.018,silver,'steel');
      }
      if(j===0||j===13){
        for(const y of [.15,1.29,2.43,3.37])block(x,y,z,.096,.07,1.26,blue,'steel');
        const end=x+Math.sign(x)*.25;
        for(const dz of [-.84,.84])block(end,.4,z+dz,.087,.8,.087,yellow);
        block(end,.76,z,.085,.075,1.76,yellow);
      }
      if(j===13)continue;
      for(let l=0;l<3;l++){
        const y=.09+l*1.14;
        for(const dz of [-.59,.59]){
          block(x+1.27,y,z+dz,2.52,.118,.074,orange,'paint');
          block(x+1.05,y,z+dz+.04,.21,.057,.008,0xf8eed7);
        }
        block(x+1.27,y+.016,z,2.43,.05,1.09,0x586371,'steel');
        for(const off of [.65,1.89])if(rand()>.054)load(x+off,y+.068,z);else pallet(x+off,y+.068,z);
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
  // The concrete envelope stops at each sill and resumes at its lintel.
  for(const [y,h] of [[2.12,4.24],[8.095,4.75]]){
    block(0,y,-17.2,52,h,.22,0x868788,'steel');
    for(let i=-100;i<=100;i++)block(i*.25,y,-17.04,.034,h,.07,0x9ca5a7,'steel');
  }
  for(const side of [-1,1])block(side*24.375,4.98,-17.2,3.25,1.48,.22,0x777d84,'steel');
  for(let i=-5;i<=5;i++){
    const x=i*4.55;
    block(x,4.8,-16.77,.23,9.6,.39,0x3f454e,'steel');
    block(x,.47,-16.73,.34,.94,.46,yellow);
    block(x,4.98,-17.16,.45,1.48,.16,0x434a53,'steel');
    if(i===5)continue;
    for(let k=0;k<6;k++){
      const X=x+.56+k*.685;
      block(X,4.99,-16.935,.646,1.37,.092,pick([0xcbdfe6,0xc6d8d1,0xedf2e8]),'glass');
      block(X,4.93,-16.86,.69,.059,.055,0x505c66);
      block(X-.343,4.98,-16.91,.042,1.48,.068,0x344351,'steel');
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
    block(x,7.91,0,.24,5.14,38,0x8c9091,'steel');
    for(const a of [-1,1])block(x,2.67,a*17.625,.24,5.34,2.75,0x8c9091,'steel');
    for(const offset of [-1.5,-.5,.5,1.5])block(x,2.67,offset*6.9,.24,5.34,2,0x8c9091,'steel');
    for(let j=-2;j<=2;j++){
      const z=6.9*j;
      for(const [y,h] of [[.704,1.408],[3.57,3.54]]){
        block(x-sign*.16,y,z,.18,h,4.9,dark);
        const ribs=Math.ceil(h/.26);
        for(let k=0;k<ribs;k++)block(x-sign*.26,y-h/2+(k+.5)*h/ribs,z,.063,h/ribs-.011,4.57,0xb5b8bc,'steel');
      }
      for(const dz of [-1.41,-.47,.47,1.41])block(x-sign*.26,1.604,z+dz,.055,.392,.8,0xebf9ff,'glass');
      for(const dz of [-.94,0,.94])block(x-sign*.26,1.604,z+dz,.064,.392,.14,dark);
      for(const dz of [-2.13,2.13])block(x-sign*.26,1.604,z+dz,.064,.392,.64,0xabb6bf);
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
    if(i<0){load(x,0,14.45);load(x+1.22,0,14.45);}
  }
  for(const x of [-21.4,21.4]){
    for(let i=0;i<6;i++){
      const z=-14.4+i*5.68;
      for(const dz of [0,1.53])block(x,.48,z+dz,.088,.96,.088,yellow);
      for(const y of [.42,.92])block(x,y,z+.77,.085,.081,1.59,yellow);
      for(const dz of [0,1.53])block(x,.06,z+dz,.24,.12,.17,dark);
    }
  }
  // Welded shipping cages, nested euro pallets and a marked outbound staging strip.
  function cage(x,z){
    block(x,.13,z,1.31,.1,1.17,0x676f78,'steel');
    load(x,.18,z);
    for(const a of [-1,1]){
      for(const b of [-1,1])block(x+a*.64,.68,z+b*.57,.045,1.36,.045,dark,'steel');
      for(const y of [.33,.81,1.34]){
        block(x,y,z+a*.57,1.32,.031,.034,silver,'steel');
        block(x+a*.64,y,z,.034,.031,1.15,silver,'steel');
      }
      for(let j=-5;j<=5;j++){
        block(x+j*.108,.79,z+a*.57,.012,1.1,.012,0x586776,'steel');
        block(x+a*.64,.79,z+j*.096,.012,1.1,.012,0x586776,'steel');
      }
    }
  }
  for(let j=0;j<10;j++){
    const x=-1.9+j*2.08;

    if(j===0||j===9)continue;
    if(j%3!==2)cage(x+1,12.41);
    else {pallet(x+1,0,12.41);pallet(x+1,.16,12.41);load(x+1,.32,12.41);}
    load(x+1,0,13.93);
  }
  for(const z of [-11.4,-9.9,8.85,10.25])cage(19.25,z);
  for(const x of [-18.6,-17.35,-16.1])for(let n=0;n<5;n++)pallet(x,n*.16,12.4);
  // Braced columns, conduits, wall luminaires and loading-bay equipment.
  for(let i=-5;i<5;i++){
    const X=i*4.55;
    for(const dx of [.29,.36])block(X+dx,3.1,-16.59,.033,6.2,.041,0xc2c3bd,'steel');
    for(let j=0;j<3;j++)block(X+2.25,2.7+j*.095,-16.57,4.54,.038,.049,0x45464b,'steel');
    for(const dx of [-.11,.11])block(X+dx,4.4,-16.58,.043,8.8,.18,0x242f3b,'steel');
    if(i%3===0)for(const d of [-1,1])bar(X+2.28,5.63,-16.47,4.45,3.68*d,0,.071,0x273342);
    for(const dx of [1.32,3.15])block(X+dx,3.57,-16.26,.023,1.05,.024,dark);
    block(X+2.24,3.12,-16.26,2.11,.125,.23,0x42474d,'steel');
    block(X+2.24,3.071,-16.14,2.04,.062,.1,0xffffff,'light');
    for(const x of [-23.28,23.28]){
      const z=6.9*i;
      if(Math.abs(i)>2)continue;
      for(const dz of [-2.4,2.4]){
        block(x,3.2,z+dz,.18,6.4,.13,0x394251,'steel');
        block(x*.993,1.55,z+dz,.26,.45,.21,0xeeab2a);
        block(x*.986,1.63,z+dz,.054,.11,.08,0xbd2820);
      }
      block(x,5.42,z,.28,.31,5.1,0x343b46,'steel');
      block(x*.989,5.33,z,.093,.069,3.4,0xe5f2ff,'light');
    }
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
  // Door motors, guide tracks, guards and floor-mounted cabinets.
  for(const x of [-23.8,23.8]){
    const sign=Math.sign(x);
    for(let i=-2;i<=2;i++){
      const z=6.9*i;
      for(const a of [-1,1]){
        const v=z+a*2.83;
        block(x-sign*.63,4.7,v,.23,9.4,.27,0x303a44,'steel');
        block(x-sign*.76,1.9,v,.18,.72,.48,0xb7bdc5,'steel');
        block(x-sign*.87,1.93,v,.046,.19,.28,dark);
        block(x-sign*.91,1.93,v,.033,.077,.077,0xe55022);
        block(x-sign*.68,3.98,v+a*.17,.045,3.99,.042,silver,'steel');
        for(let k=0;k<4;k++)block(x-sign*.714,.1+k*.213,v,.31,.16,.34,k%2?dark:yellow);
        block(x-sign*.7,6.17,z,.18,.13,6.9,0x616d77,'steel');
      }
    }
  }
  function bot(x,z,bin){
    const rounded=(y,w,h,d,c)=>block(x,y,z,w,h,d,c,'plastic','round');
    rounded(.17,1.24,.25,.83,0x242b33);
    rounded(.375,1.32,.28,.88,0xeef1ed);
    rounded(.523,1.11,.064,.74,0x37414b);
    for(const a of [-1,1]){
      block(x+a*.54,.539,z,.056,.021,.64,0x697683,'steel');
      for(const b of [-1,1]){
        block(x+a*.57,.411,z+b*.407,.116,.127,.056,orange,'plastic');
        block(x+a*.516,.264,z+b*.431,.138,.035,.034,0x00c5e0,'light');
        block(x+a*.589,.47,z+b*.342,.067,.022,.094,0x111921);
      }
    }
    for(const dz of [-.425,.425]){
      for(const dx of [-.38,.38]){
        block(x+dx,.155,z+dz,.304,.304,.1,0x171c22,'rubber','wheel');
        block(x+dx,.155,z+dz*1.12,.146,.146,.015,silver,'steel','wheel');
      }
      block(x,.335,z+dz,.41,.13,.04,dark);
      for(const dx of [-.239,.239])block(x+dx,.396,z+dz,.046,.048,.045,0x162429);
      for(let v=-3;v<=3;v++)block(x+v*.046,.301,z+dz*1.05,.021,.027,.014,0x506273);
      block(x,.36,z+dz*1.055,.3,.03,.013,0x00eeff,'light');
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
      for(const a of [-1,1]){
        block(x+a*.443,.776,z,.021,.33,.578,0x134e8b,'plastic');
        block(x+a*.462,.848,z,.022,.068,.208,0x122844);
        block(x+a*.471,.70,z+.096,.009,.094,.156,0xfcf7f0,'label');
        for(let v=-2;v<=2;v++)block(x+a*.458,.739,z+v*.124,.02,.326,.018,0x3c7db6,'plastic');
        block(x,.816,z+a*.316,.209,.118,.008,0xe3e8ed,'label');
        block(x,.589,z+a*.31,.892,.027,.034,0x4884b7,'plastic');
        block(x+a*.426,.962,z,.034,.064,.63,0x2868a9,'plastic');
        block(x,.962,z+a*.306,.89,.064,.035,0x2868a9,'plastic');
      }
      for(let k=-2;k<=2;k++)block(x+k*.152,.987,z,.022,.01,.518,0x2d5a91,'plastic');
      for(let k=-2;k<=2;k++)block(x+k*.15,.74,z+.309,.022,.34,.017,0x5088bc);
    }
  }
  [[9,-9.98,0],[-7,-2.8,1],[.1,-2.8,0],[6.3,-2.8,0],[12.2,-2.8,1],[-9.5,4,0],[6.8,4,1]].forEach(args=>bot(args[0],args[1]-1.05,args[2]));
  for(const [key,items] of batches){
    const [kind,mat]=key.split('_'),[roughness,metalness]=materials[mat];
    const g=kind==='skin'?new RoundedBoxGeometry(1,1,1,1,.038):kind==='round'?new RoundedBoxGeometry(1,1,1,2,.119):kind==='wheel'?new T.CylinderGeometry(.5,.5,1,16).rotateX(Math.PI/2):new T.BoxGeometry();
    if(mat==='concrete'){
      // Keep the side and underside UVs on unpainted concrete.
      const uv=g.attributes.uv;
      for(let j=0;j<uv.count;j++)if(g.attributes.normal.getY(j)<.99)uv.setXY(j,.01,.01);
    }
    const m=new T.MeshStandardMaterial({roughness,metalness});
    if(mat==='film'){m.transparent=true;m.opacity=.21;m.depthWrite=false;m.envMapIntensity=1.5}
    if(mat==='glass'){m.transparent=true;m.opacity=.21;m.depthWrite=false}
    if(mat==='light'){m.emissive.set(0xdff7ff);m.emissiveIntensity=1.6}
    const objects=new T.InstancedMesh(g,m,items.length);
    objects.name=key;objects.castShadow=mat!=='concrete'&&mat!=='light'&&mat!=='glass'&&mat!=='film';objects.receiveShadow=true;
    items.forEach(([matrix,color],i)=>{objects.setMatrixAt(i,matrix);objects.setColorAt(i,color)});
    hall.add(objects);
  }
  return hall;
}
