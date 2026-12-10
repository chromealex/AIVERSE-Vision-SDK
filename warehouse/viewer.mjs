import {applyFinishes,noiseGLSL} from './finishes.mjs';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {SAOPass} from 'three/addons/postprocessing/SAOPass.js';
import {Reflector} from 'three/addons/objects/Reflector.js';
import {makeRoof,fixtures} from './roof.mjs';
import {floorPixels,WIDTH,HEIGHT} from './markings.mjs';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {makeWarehouse} from './scene.mjs';
import {wearGLSL} from './concrete.mjs';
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
  scene.background=new T.Color(0xc5ddf3);
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.12;
  const roof=makeRoof();
  scene.add(roof);
  // Capture the closed room, including glazing and luminaire emitters, for indirect light.
  const pmrem=new T.PMREMGenerator(renderer);
  const cube=new T.WebGLCubeRenderTarget(64,{type:T.HalfFloatType});
  const probe=new T.CubeCamera(.08,100,cube);
  probe.position.set(1,4.8,2);
  let environment,relight=true;
  const front=new T.Mesh(new T.PlaneGeometry(47.6,10.48),new T.MeshStandardMaterial({color:0x858d98}));
  front.rotation.y=Math.PI;front.position.set(0,5.24,18.99);
  front.material.shadowSide=T.DoubleSide;front.castShadow=true;scene.add(front);
  const sun=new T.DirectionalLight(0xffeed4,5.8);
  sun.position.set(33,16,-14);sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-33,right:33,bottom:-28,top:28,near:.1,far:91});
  sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.012;sun.shadow.bias=-.00009;
  scene.add(sun);
  const lamps=fixtures.map(([x,y,z],i)=>{
    const lamp=new T.SpotLight(0xfff8ec,96,21,1.02,.52,2);
    lamp.position.set(x,y,z);lamp.target.position.set(x,0,z);
    lamp.castShadow=i%3===1;
    lamp.shadow.mapSize.set(1024,1024);lamp.shadow.normalBias=.018;
    lamp.shadow.bias=-.00015;lamp.shadow.camera.near=.11;
    scene.add(lamp,lamp.target);
    return lamp;
  });
  const hall=makeWarehouse();scene.add(hall);applyFinishes(hall);
  const floor=hall.children.find(o=>o.name==='box_concrete');
  const paint=new T.DataTexture(floorPixels(),WIDTH,HEIGHT,T.RGBAFormat);
  paint.colorSpace=T.SRGBColorSpace;
  paint.generateMipmaps=true;
  paint.minFilter=T.LinearMipmapLinearFilter;paint.magFilter=T.LinearFilter;
  paint.anisotropy=Math.min(16,renderer.capabilities.getMaxAnisotropy());
  paint.needsUpdate=true;
  floor.material.map=paint;
  const loader=new T.TextureLoader();
  const scans=['__floor_diff__','__floor_nor_gl__','__floor_rough__'].map(url=>{
    const map=loader.load(url,()=>{relight=true;draw()});
    map.wrapS=map.wrapT=T.RepeatWrapping;
    map.anisotropy=paint.anisotropy;
    return map;
  });
  // A separate reflected camera renders the real props exactly once per view.
  const mirror=new Reflector(new T.PlaneGeometry(54,39),{textureWidth:960,textureHeight:600,multisample:0,clipBias:.001});
  mirror.rotation.x=-Math.PI/2;mirror.updateMatrixWorld(true);
  const reflectMix={value:1};
  // Filter the reflected scene before sampling it, including subpixel emitters.
  const mirrorTarget=mirror.getRenderTarget();
  mirrorTarget.texture.generateMipmaps=true;
  mirrorTarget.texture.minFilter=T.LinearMipmapLinearFilter;
  mirrorTarget.texture.magFilter=T.LinearFilter;
  floor.material.onBeforeCompile=shader=>{
    scans.forEach((value,i)=>shader.uniforms['scan'+i]={value});
    shader.uniforms.uPlanar=mirror.material.uniforms.tDiffuse;
    shader.uniforms.uProjection=mirror.material.uniforms.textureMatrix;
    shader.uniforms.uStrength=reflectMix;
    shader.vertexShader='varying vec3 floorPos;\n'+shader.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\nfloorPos=(instanceMatrix*vec4(transformed,1.)).xyz;');
    shader.fragmentShader=noiseGLSL+wearGLSL+'uniform sampler2D scan0,scan1,scan2,uPlanar;uniform mat4 uProjection;uniform float uStrength;varying vec3 floorPos;\n'+shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
      vec2 p=floorPos.xz;
      float pixel=max(length(dFdx(p)),length(dFdy(p)));
      mat2 spin=mat2(.8,.6,-.6,.8);
      vec3 base=layer(p,.61,spin,pixel), mid=layer(p,2.4,spin*spin,pixel);
      vec3 mottling=layer(p,8.75,spin*spin*spin,pixel);
      vec3 grit=layer(p,35.,spin,pixel),speck=layer(p,139.,spin*spin,pixel);
      float streak=.72*base.x+.43*mid.x+.25*mottling.x;
      // Crossfade two orientations in world space to break repeated scuff patterns.
      vec2 uvA=p*vec2(1.,-1.)/2.65;
      vec2 uvB=spin*uvA*.73+vec2(.32,.54);
      float blend=smoothstep(-.28,.28,base.x+.55*mid.x);
      float grain=mix(texture2D(scan0,uvA).g,texture2D(scan0,uvB).g,blend);
      float abrasion=mix(texture2D(scan2,uvA).r,texture2D(scan2,uvB).r,blend);
      vec2 relief=mix(texture2D(scan1,uvA).rg-.5,(texture2D(scan1,uvB).rg-.5)*spin,blend);
      float unpainted=1.-smoothstep(.05,.4,diffuseColor.r-diffuseColor.b);
      float rackDistance=abs(mod(p.y+16.45,6.8)-3.4);
      float wear=1.-smoothstep(.018,.145,abs(abs(rackDistance-2.37)-.32));
      float tire=wear*smoothstep(.18,.84,vnoise(vec2(p.x*1.24,p.y*12.)));
      float eroded=surfaceWear(p);
      float pit=smoothstep(.25,.55,grit.x+.52*speck.x);
      diffuseColor.rgb*=(.94+.05*grit.x+.06*speck.x+streak*.16-.17*tire-.08*pit+.09*eroded)*clamp(1.+(grain-.235)*mix(.48,2.4,unpainted),.52,1.43);
      `).replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>
      roughnessFactor=clamp(roughness+.48*(abrasion-.68)+.09*streak+.10*eroded+.07*pit-.055*tire+.035*grit.x,.59,.9);
      `).replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
      vec2 slope=relief*vec2(-1.25,1.25)+.005*mid.yz+.005*mottling.yz+.005*grit.yz;
      normal=normalize(normal+mat3(viewMatrix)*vec3(-slope.x,0.,-slope.y));
      `).replace('#include <opaque_fragment>',`
      vec4 uvH=uProjection*vec4(floorPos.x,-floorPos.z,0.,1.);
      vec2 uvMirror=uvH.xy/uvH.w;
      vec3 bump=inverseTransformDirection(normal,viewMatrix);
      uvMirror+=bump.xz*.023+vec2(streak,grit.x)*vec2(.002,.003);
      vec2 resolution=vec2(textureSize(uPlanar,0));
      vec2 radius=roughnessFactor*roughnessFactor*vec2(.027,.047);
      float lod=max(0.,log2(max(radius.x*resolution.x,radius.y*resolution.y)*.65));
      vec3 reflection=vec3(0.);
      for(int k=0;k<9;k++){
        float a=float(k)*2.399963;
        vec2 shift=vec2(cos(a),sin(a))*radius*sqrt(float(k)/9.);
        reflection+=textureLod(uPlanar,uvMirror+shift,lod).rgb/9.;
      }
      float edge=pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),3.);
      float coat=(.055+.095*edge)*(1.72-roughnessFactor);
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
  const indirectIntensity=()=>document.getElementById('bounce3').checked?1.55:0;
  function updateLighting(){
    const ao=document.getElementById('ao3').checked;
    sao.enabled=ao;
    scene.environmentIntensity=indirectIntensity();
    draw();
  }
  for(const id of ['ao3','bounce3'])document.getElementById(id).onchange=updateLighting;
  document.getElementById('mirror3').onchange=e=>{reflectMix.value=Number(e.target.checked);draw()};
  const glazing=hall.children.find(o=>o.name==='box_glass');
  function daylight(){
    const bearing=Number(document.getElementById('sun3').value)*Math.PI/180;
    sun.position.set(37*Math.cos(bearing),11.7,-37*Math.sin(bearing));
    glazing.castShadow=document.getElementById('shutters3').checked;
    glazing.material.opacity=glazing.castShadow?1:.21;
    const enabled=document.getElementById('lights3').checked;
    lamps.forEach(lamp=>lamp.intensity=enabled?96:0);
    roof.getObjectByName('roof_led').material.emissiveIntensity=enabled?2.2:0;
    hall.getObjectByName('box_light').material.emissiveIntensity=enabled?1.6:0;
    scene.background.set(glazing.castShadow?0x101018:0xc5ddf3);
    relight=true;draw();
  }
  document.getElementById('lights3').onchange=daylight;
  const roofControl=document.getElementById('roof3');
  roofControl.onchange=()=>draw();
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
      // Never recompute shadows, room irradiance or planar reflections from a cutaway.
      roof.visible=true;
      if(relight){
        const prior=reflectMix.value;
        reflectMix.value=0;
        scene.environment=null;
        renderer.shadowMap.needsUpdate=true;
        probe.update(renderer,scene);
        environment=pmrem.fromCubemap(cube.texture,environment);
        scene.environment=environment.texture;scene.environmentIntensity=indirectIntensity();
        reflectMix.value=prior;
        relight=false;
      }
      if(reflectMix.value){
        floor.visible=false;
        try{mirror.onBeforeRender(renderer,scene,camera)}finally{floor.visible=true}
      }
      sao.params.saoKernelRadius=Math.max(11,Math.min(34,24*view.clientWidth/1350))*renderer.getPixelRatio();
      roof.visible=roofControl.checked;
      try{composer.render()}finally{roof.visible=true}});
  }
  function preset(x,y,z,tx,ty,tz){
    roofControl.checked=y<9;
    camera.position.set(x,y,z);controls.target.set(tx,ty,tz);controls.update();draw();
  }
  const home=()=>preset(-13,32,36,0,1.15,-.42);
  function resize(){
    const w=view.clientWidth,h=view.clientHeight;if(!w||!h)return;
    camera.aspect=w/h;
    camera.fov=T.MathUtils.radToDeg(2*Math.atan(Math.max(.277,.442/camera.aspect)));
    camera.updateProjectionMatrix();renderer.setSize(w,h,false);
    composer.setSize(w,h);
    const scale=Math.min(renderer.getPixelRatio(),2048/Math.max(w,h));
    mirrorTarget.setSize(Math.round(w*scale),Math.round(h*scale));
    draw();
  }
  controls.addEventListener('change',draw);
  document.getElementById('home3').onclick=home;
  document.getElementById('down3').onclick=()=>preset(0,51,.01,0,0,-1);
  document.getElementById('interior3').onclick=()=>preset(-19.1,3.5,10.26,1,3.99,-5.7);
  document.getElementById('pack3').onclick=()=>preset(-14.85,1.97,-4.24,-13.1,1.57,-6.12);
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
