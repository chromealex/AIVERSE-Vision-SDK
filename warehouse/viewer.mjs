import {applyFinishes,noiseGLSL} from './finishes.mjs';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {SAOPass} from 'three/addons/postprocessing/SAOPass.js';
import {Reflector} from 'three/addons/objects/Reflector.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {makeWarehouse} from './scene.mjs';
const wearGLSL=`
float scratchLayer(vec2 p,float seed){
  vec2 cell=floor(p);
  vec2 q=fract(p)-.5;
  float r=vhash(cell+seed);
  float slope=(vhash(cell+seed+8.1)-.5)*.51;
  float distanceToCut=abs(q.y-q.x*slope-(r-.5)*.65);
  float width=max(.002,min(.15,fwidth(distanceToCut)));
  float scratch=1.-smoothstep(.001,.002+width,distanceToCut);
  return scratch*min(1.,.008/width)*(1.-smoothstep(.12,.48,abs(q.x)))*step(.28,r);
}
float surfaceWear(vec2 p){
  mat2 r=mat2(.8,.6,-.6,.8);
  return clamp(scratchLayer(p*vec2(.8,2.),.19)+scratchLayer(r*p*vec2(1.7,3.),.53)
        +scratchLayer(r*r*p*vec2(.66,1.32),.73)+scratchLayer(p*vec2(.37,5.),.87),0.,1.);
}
`;
function start(){
  const view=document.querySelector('#showroom');
  const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.5));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;
  renderer.shadowMap.needsUpdate=true;
  renderer.domElement.style.cssText='display:block;width:100%;height:100%;touch-action:none';
  view.append(renderer.domElement);
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(39,1,.1,180);
  scene.background=new T.Color(0xc5ddf3);
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.03;
  const env=new RoomEnvironment(),pmrem=new T.PMREMGenerator(renderer);
  scene.environment=pmrem.fromScene(env,.04).texture;
  scene.environmentIntensity=.26;
  env.dispose();pmrem.dispose();
  scene.add(new T.HemisphereLight(0xe4efff,0x838597,.52));
  // The roof is visible from inside. Its reverse face casts shadows in the cutaway view.
  const ceiling=new T.Mesh(new T.PlaneGeometry(51,39),new T.MeshStandardMaterial({color:0x818893}));
  ceiling.rotation.x=Math.PI/2;ceiling.position.y=10.4;ceiling.castShadow=true;
  ceiling.material.shadowSide=T.DoubleSide;scene.add(ceiling);
  const sun=new T.DirectionalLight(0xffeed4,5.8);
  sun.position.set(33,16,-14);sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-33,right:33,bottom:-28,top:28,near:.1,far:91});
  sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.012;sun.shadow.bias=-.00009;
  scene.add(sun);
  for(const z of [-10.2,-3.35,3.35,10.3]){
    for(const x of [-12,0,12]){
      const lamp=new T.PointLight(0xfff8ec,55,17,2);
      lamp.position.set(x,8.6,z);scene.add(lamp);
    }
  }
  const hall=makeWarehouse();scene.add(hall);applyFinishes(hall);
  const floor=hall.children.find(o=>o.name==='box_concrete');
  // A separate reflected camera renders the real props exactly once per view.
  const mirror=new Reflector(new T.PlaneGeometry(54,39),{textureWidth:960,textureHeight:600,multisample:0,clipBias:.001});
  mirror.rotation.x=-Math.PI/2;mirror.updateMatrixWorld(true);
  const reflectMix={value:1};
  floor.material.roughness=.38;
  floor.material.onBeforeCompile=shader=>{
    shader.uniforms.uPlanar=mirror.material.uniforms.tDiffuse;
    shader.uniforms.uProjection=mirror.material.uniforms.textureMatrix;
    shader.uniforms.uStrength=reflectMix;
    shader.vertexShader='varying vec3 floorPos;\n'+shader.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\nfloorPos=(instanceMatrix*vec4(transformed,1.)).xyz;');
    shader.fragmentShader=noiseGLSL+wearGLSL+'uniform sampler2D uPlanar;uniform mat4 uProjection;uniform float uStrength;varying vec3 floorPos;\n'+shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
      vec2 p=floorPos.xz;
      float grain=vnoise(p*97.);
      float clouds=.46*vnoise(p*.56)+.28*vnoise(p*2.7)+.16*vnoise(p*9.)+.1*vnoise(p*27.);
      float streak=2.*clouds-1.;
      float rackDistance=abs(mod(p.y+16.45,6.8)-3.4);
      float wear=1.-smoothstep(.027,.14,abs(abs(rackDistance-2.37)-.32));
      float tire=wear*smoothstep(.19,.81,vnoise(vec2(p.x*1.24,p.y*16.)));
      float eroded=surfaceWear(p);
      float pit=smoothstep(.76,.97,vnoise(p*84.));
      diffuseColor.rgb*=.85+grain*.10+streak*.44-.20*tire-.22*pit+.34*eroded;
      `).replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>
      roughnessFactor=clamp(.36+.24*streak+.26*eroded+.2*pit-.1*tire,.18,.77);
      `).replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
      vec3 dp1=dFdx(-vViewPosition),dp2=dFdy(-vViewPosition);
      vec3 r1=cross(dp2,normal),r2=cross(normal,dp1);
      float d=dot(dp1,r1);
      float height=.00065*grain+.012*clouds-.0014*pit-.0022*eroded;
      vec3 slope=sign(d)*(dFdx(height)*r1+dFdy(height)*r2);
      normal=normalize(normal-slope/max(abs(d),.0000001));
      `).replace('#include <opaque_fragment>',`
      vec4 uvH=uProjection*vec4(floorPos.x,-floorPos.z,0.,1.);
      vec2 uvMirror=uvH.xy/uvH.w;
      vec3 bump=inverseTransformDirection(normal,viewMatrix);
      uvMirror+=bump.xz*.023+vec2(streak,grain-.5)*vec2(.002,.003);
      vec3 reflection=vec3(0.);
      for(int k=0;k<13;k++){
        float a=float(k)*2.399963;
        vec2 shift=vec2(cos(a)*.00145,sin(a)*.0035)*sqrt(float(k))*(.28+1.85*roughnessFactor);
        reflection+=texture2D(uPlanar,uvMirror+shift).rgb/13.;
      }
      float edge=pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),3.);
      float coat=clamp(.46-.55*roughnessFactor+.23*edge,.11,.58);
      outgoingLight=mix(outgoingLight,reflection,coat*uStrength);
      #include <opaque_fragment>`);
  };
  const composer=new EffectComposer(renderer,new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType,samples:2}));
  const sao=new SAOPass(scene,camera);
  Object.assign(sao.params,{saoBias:.32,saoIntensity:.037,saoScale:4.7,saoKernelRadius:21,
    saoMinResolution:.00005,saoBlur:true,saoBlurRadius:4,saoBlurStdDev:2,saoBlurDepthCutoff:.0018});
  composer.addPass(new RenderPass(scene,camera));
  composer.addPass(sao);
  composer.addPass(new OutputPass());
  document.getElementById('ao3').onchange=e=>{sao.enabled=e.target.checked;draw()};
  document.getElementById('mirror3').onchange=e=>{reflectMix.value=Number(e.target.checked);draw()};
  const glazing=hall.children.find(o=>o.name==='box_glass');
  function daylight(){
    const bearing=Number(document.getElementById('sun3').value)*Math.PI/180;
    sun.position.set(37*Math.cos(bearing),11.7,-37*Math.sin(bearing));
    glazing.castShadow=document.getElementById('shutters3').checked;
    glazing.material.opacity=glazing.castShadow?1:.21;
    renderer.shadowMap.needsUpdate=true;draw();
  }
  document.getElementById('sun3').oninput=daylight;
  document.getElementById('shutters3').onchange=daylight;
  const controls=new OrbitControls(camera,renderer.domElement);
  controls.maxPolarAngle=Math.PI*.482;
  controls.minDistance=3;controls.maxDistance=64;
  let queued=false;
  function draw(){
    if(queued)return;
    queued=true;
    requestAnimationFrame(()=>{queued=false;if(!view.clientWidth)return;
      camera.updateMatrixWorld(true);
      if(reflectMix.value){
        floor.visible=false;
        try{mirror.onBeforeRender(renderer,scene,camera)}finally{floor.visible=true}
      }
      sao.params.saoKernelRadius=Math.max(11,Math.min(34,24*view.clientWidth/1350))*renderer.getPixelRatio();
      composer.render()});
  }
  function preset(x,y,z,tx,ty,tz){
    camera.position.set(x,y,z);controls.target.set(tx,ty,tz);controls.update();draw();
  }
  const home=()=>preset(-13,32,36,0,1.15,-.42);
  function resize(){
    const w=view.clientWidth,h=view.clientHeight;if(!w||!h)return;
    camera.aspect=w/h;
    camera.fov=T.MathUtils.radToDeg(2*Math.atan(Math.max(.277,.442/camera.aspect)));
    camera.updateProjectionMatrix();renderer.setSize(w,h,false);
    composer.setSize(w,h);
    mirror.getRenderTarget().setSize(Math.min(w,1024),Math.min(h,640));
    draw();
  }
  controls.addEventListener('change',draw);
  document.getElementById('home3').onclick=home;
  document.getElementById('down3').onclick=()=>preset(0,51,.01,0,0,-1);
  document.getElementById('close3').onclick=()=>preset(-16.5,1.9,-1.7,-4,.56,-4.25);
  document.getElementById("floor3").onclick=()=>preset(-9.45,1.14,-2.61,-6.8,.06,-3.02);
  new ResizeObserver(resize).observe(view);
  resize();home();daylight();
}
const show=document.getElementById('physical');
let loaded=false;
function toggle(open){
  for(const name of ['demo','spaceTab','desk','space','switch','tour3']){
    const node=document.getElementById(name);if(!node)continue;
    if(open){node.dataset.wasHidden=node.hidden?'yes':'no';node.hidden=true}
    else node.hidden=node.dataset.wasHidden==='yes';
  }
  show.hidden=!open;
  if(open&&!loaded){
    try{start();loaded=true}
    catch(e){document.getElementById('showroom').textContent='3D preview requires WebGL 2. Open the GLB model in a compatible viewer.';console.error(e)}
  }
}
document.getElementById('tour3').onclick=()=>{if(typeof stopClock==='function')stopClock();toggle(true)};
document.getElementById('closeTour').onclick=()=>toggle(false);
if(location.hash==='#warehouse'||!document.getElementById('demo'))toggle(true);
