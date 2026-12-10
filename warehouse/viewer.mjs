import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {makeWarehouse} from './scene.mjs';
function start(){
  const view=document.querySelector('#showroom');
  const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;
  renderer.shadowMap.needsUpdate=true;
  renderer.domElement.style.cssText='display:block;width:100%;height:100%;touch-action:none';
  view.append(renderer.domElement);
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(39,1,.1,180);
  scene.background=new T.Color(0x273342);
  scene.add(new T.HemisphereLight(0xfff9f2,0xb0bccf,1.47));
  const sun=new T.DirectionalLight(0xffefd7,2.2);
  sun.position.set(12,23,10);sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-32,right:32,bottom:-29,top:29,near:.1,far:90});
  sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.018;sun.shadow.bias=-.00015;
  scene.add(sun);
  const fill=new T.DirectionalLight(0xd8eaff,.45);
  fill.position.set(-7,10,9);scene.add(fill);
  const hall=makeWarehouse();scene.add(hall);
  const floor=hall.children.find(o=>o.name==='box_concrete');
  floor.material.onBeforeCompile=shader=>{
    shader.vertexShader='varying vec3 floorPos;\n'+shader.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\nfloorPos=(instanceMatrix*vec4(transformed,1.)).xyz;');
    shader.fragmentShader='varying vec3 floorPos;\n'+shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
      vec2 p=floorPos.xz;
      float grain=fract(sin(dot(floor(p*100.),vec2(12.9898,78.233)))*43758.5453);
      float streak=sin(p.x*.9+sin(p.y*1.6))*cos(p.y*.78+p.x*.2);
      float rackDistance=abs(mod(p.y+16.45,6.8)-3.4);
      float shade=(1.-smoothstep(.2,1.73,rackDistance))*(1.-smoothstep(16.2,17.4,abs(p.x)))*step(p.y,10.);
      float stripe=step(.16,fract((p.x+.54*p.y)/2.62))*step(.084,fract((p.x+.54*p.y)/.655));
      float light=stripe*(1.-smoothstep(.68,.75,abs(mod(p.y+1.5,6.8)-3.4)))*smoothstep(11.,16.,p.x);
      diffuseColor.rgb*=.87+grain*.14+streak*.086-shade*.42+light*.98;`);
  };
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
    requestAnimationFrame(()=>{queued=false;if(view.clientWidth)renderer.render(scene,camera)});
  }
  function preset(x,y,z,tx,ty,tz){
    camera.position.set(x,y,z);controls.target.set(tx,ty,tz);controls.update();draw();
  }
  const home=()=>preset(-12,32,36,0,1.2,-.65);
  function resize(){
    const w=view.clientWidth,h=view.clientHeight;if(!w||!h)return;
    camera.aspect=w/h;
    camera.fov=T.MathUtils.radToDeg(2*Math.atan(Math.max(.281,.448/camera.aspect)));
    camera.updateProjectionMatrix();renderer.setSize(w,h,false);draw();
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
