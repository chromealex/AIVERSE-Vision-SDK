// Object-local microdetail, stable across camera changes and instanced draws.
export const noiseGLSL = `
float vhash(vec2 p){
  vec3 q=fract(vec3(p.xyx)*vec3(.1031,.103,.0973));
  q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
float vnoise(vec2 p){
  vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(vhash(i),vhash(i+vec2(1.,0.)),f.x),
             mix(vhash(i+vec2(0.,1.)),vhash(i+vec2(1.)),f.x),f.y);
}
`;
const finishes={
  carton:`float grain=vnoise(face*vec2(83.,51.)+offset);
    float edge=min(min(face.x,1.-face.x),min(face.y,1.-face.y));
    diffuseColor.rgb*=(.88+.16*grain+.07*vnoise(face*8.+offset))*(.74+.26*smoothstep(.0,.022,edge));
    if(face.x>.08&&face.x<.19&&face.y<.22&&face.y>.16&&vNormal.y<.8)diffuseColor.rgb*=.5;`,
  label:`float stripe=step(.49,vhash(vec2(floor(face.x*39.),offset)));
    if(face.x>.07&&face.x<.93&&face.y>.14&&face.y<.58)diffuseColor.rgb*=1.-.86*stripe;
    if(face.x>.08&&face.x<.68&&abs(face.y-.78)<.049)diffuseColor.rgb*=.17;`,
  wrap:`float ripple=vnoise(face*vec2(5.,68.)+offset);
    float band=fract(face.y*5.+.14*sin(face.x*8.+offset));
    diffuseColor.rgb*=.75+.42*ripple+.14*step(.91,band);
    diffuseColor.rgb+=.16*smoothstep(.65,.94,ripple);`,
  wood:`diffuseColor.rgb*=.65+.54*vnoise(face*vec2(5.,53.)+offset);`,

};
export function applyFinishes(hall){
  for(const part of hall.children){
    const type=part.name.split('_')[1],body=finishes[type];
    if(!body)continue;
    part.material.customProgramCacheKey=()=>type;
    part.material.onBeforeCompile=shader=>{
      const vary='varying vec2 face; varying float offset; varying vec3 physical;\n';
      shader.vertexShader=vary+shader.vertexShader.replace('#include <project_vertex>',`#include <project_vertex>
        face=uv; offset=fract(instanceMatrix[3].x*.613+instanceMatrix[3].z*.14)*25.;
        physical=(instanceMatrix*vec4(transformed,1.)).xyz;`);
      shader.fragmentShader=vary+noiseGLSL+shader.fragmentShader.replace('#include <color_fragment>','#include <color_fragment>\n'+body);
    };
  }
}
