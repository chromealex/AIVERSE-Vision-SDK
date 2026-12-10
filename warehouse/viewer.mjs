import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {SAOPass} from 'three/addons/postprocessing/SAOPass.js';
import {Reflector} from 'three/addons/objects/Reflector.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {makeWarehouse} from './scene.mjs';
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
  scene.background=new T.Color(0x273342);
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.03;
  const env=new RoomEnvironment(),pmrem=new T.PMREMGenerator(renderer);
  scene.environment=pmrem.fromScene(env,.04).texture;
  scene.environmentIntensity=.22;
  env.dispose();pmrem.dispose();
  scene.add(new T.HemisphereLight(0xe4efff,0x697991,.33));
  const sun=new T.DirectionalLight(0xffedce,3.35);
  sun.position.set(15,21,10);sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-32,right:32,bottom:-29,top:29,near:.1,far:90});
  sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.018;sun.shadow.bias=-.00015;
  scene.add(sun);
  const fill=new T.DirectionalLight(0xb6d4ff,.64);
  fill.position.set(-7,10,9);scene.add(fill);
  const hall=makeWarehouse();scene.add(hall);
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
    shader.fragmentShader='uniform sampler2D uPlanar;uniform mat4 uProjection;uniform float uStrength;varying vec3 floorPos;\n'+shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
      vec2 p=floorPos.xz;
      float grain=fract(sin(dot(floor(p*100.),vec2(12.9898,78.233)))*43758.5453);
      float streak=sin(p.x*.9+sin(p.y*1.6))*cos(p.y*.78+p.x*.2);
      float rackDistance=abs(mod(p.y+16.45,6.8)-3.4);
      float shade=(1.-smoothstep(.2,1.73,rackDistance))*(1.-smoothstep(16.2,17.4,abs(p.x)))*step(p.y,10.);
      vec2 lattice=vec2(p.x+.56*p.y,p.y-.22*p.x);
      float panes=smoothstep(.04,.085,abs(fract(lattice.x/1.49)-.5))*smoothstep(.028,.075,abs(fract(lattice.y/1.22)-.5));
      float shafts=(1.-smoothstep(1.37,1.62,abs(mod(lattice.x+4.4,11.)-5.5)))*panes;
      float daylight=shafts*(.3+.7*smoothstep(-10.,10.,p.x));
      diffuseColor.rgb*=.72+grain*.14+streak*.105-shade*.43;
      diffuseColor.rgb+=vec3(.46,.43,.37)*daylight*(1.-shade);
      `).replace('#include <opaque_fragment>',`
      vec4 uvH=uProjection*vec4(floorPos.x,-floorPos.z,0.,1.);
      vec2 uvMirror=uvH.xy/uvH.w;
      uvMirror+=vec2(streak,grain-.5)*vec2(.0009,.003);
      vec3 reflection=vec3(0.);
      for(int k=0;k<13;k++){
        float a=float(k)*2.399963;
        vec2 shift=vec2(cos(a)*.00145,sin(a)*.0035)*sqrt(float(k))*(.8+.35*streak);
        reflection+=texture2D(uPlanar,uvMirror+shift).rgb/13.;
      }
      float edge=pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),3.);
      float coat=clamp(.29+.065*streak+.25*edge,.12,.58);
      outgoingLight=mix(outgoingLight,reflection,coat*uStrength);
      #include <opaque_fragment>`);
  };
  const composer=new EffectComposer(renderer,new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType,samples:2}));
  const sao=new SAOPass(scene,camera);
  Object.assign(sao.params,{saoBias:.32,saoIntensity:.044,saoScale:4.7,saoKernelRadius:21,
    saoMinResolution:.00005,saoBlur:true,saoBlurRadius:4,saoBlurStdDev:2,saoBlurDepthCutoff:.0018});
  composer.addPass(new RenderPass(scene,camera));
  composer.addPass(sao);
  composer.addPass(new OutputPass());
  document.getElementById('ao3').onchange=e=>{sao.enabled=e.target.checked;draw()};
  document.getElementById('mirror3').onchange=e=>{reflectMix.value=Number(e.target.checked);draw()};
  // Contact shadows under the seven display robots, using their deck transforms.
  const decks=hall.children.find(o=>o.name==='round_plastic');
  const contact=new T.ShaderMaterial({transparent:true,depthWrite:false,
    vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'varying vec2 v;void main(){float a=1.-smoothstep(.15,.5,length(v-.5));gl_FragColor=vec4(.02,.025,.03,a*.58);}'});
  for(let i=0;i<decks.count;i++){
    const m=new T.Matrix4();decks.getMatrixAt(i,m);
    if(Math.abs(m.elements[13]-.17)>.001)continue;
    const patch=new T.Mesh(new T.PlaneGeometry(2.4,1.74),contact);
    patch.rotation.x=-Math.PI/2;patch.position.set(m.elements[12],.02,m.elements[14]);scene.add(patch);
  }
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
  const home=()=>preset(-12,32,36,0,1.2,-.65);
  function resize(){
    const w=view.clientWidth,h=view.clientHeight;if(!w||!h)return;
    camera.aspect=w/h;
    camera.fov=T.MathUtils.radToDeg(2*Math.atan(Math.max(.281,.448/camera.aspect)));
    camera.updateProjectionMatrix();renderer.setSize(w,h,false);
    composer.setSize(w,h);
    mirror.getRenderTarget().setSize(Math.min(w,1024),Math.min(h,640));
    draw();
  }
  controls.addEventListener('change',draw);
  document.getElementById('home3').onclick=home;
  document.getElementById('down3').onclick=()=>preset(0,51,.01,0,0,-1);
  document.getElementById('close3').onclick=()=>preset(-16.5,1.9,-1.7,-4,.56,-4.25);
  new ResizeObserver(resize).observe(view);
  resize();home();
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
