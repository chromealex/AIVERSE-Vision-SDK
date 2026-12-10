// Analytic, band-limited gradient noise. Value and both partial derivatives are
// evaluated at the fragment, never from finite differences of quantized height.
export const wearGLSL=`
vec2 gradientAt(vec2 cell){
  float t=6.2831853*vhash(cell);
  return vec2(cos(t),sin(t));
}
vec3 microSurface(vec2 q){
  vec2 i=floor(q),p=fract(q);
  vec2 a=gradientAt(i),b=gradientAt(i+vec2(1.,0.)),c=gradientAt(i+vec2(0.,1.)),d=gradientAt(i+1.);
  vec2 u=p*p*p*(p*(p*6.-15.)+10.);
  vec2 du=30.*p*p*(p-1.)*(p-1.);
  float va=dot(a,p),vb=dot(b,p-vec2(1.,0.)),vc=dot(c,p-vec2(0.,1.)),vd=dot(d,p-1.);
  vec2 rows=vec2(mix(va,vb,u.x),mix(vc,vd,u.x));
  vec2 grad=mix(mix(a,b,u.x),mix(c,d,u.x),u.y)+du*vec2(mix(vb-va,vd-vc,u.y),rows.y-rows.x);
  return vec3(mix(rows.x,rows.y,u.y),grad);
}
vec3 layer(vec2 p,float frequency,mat2 rot,float footprint){
  float weight=1.-smoothstep(.20,.78,frequency*footprint);
  if(weight<=0.)return vec3(0.);
  vec3 n=microSurface(rot*p*frequency);
  return vec3(n.x,n.yz*rot)*weight;
}
float scratchLayer(vec2 p,float seed){
  vec2 cell=floor(p);
  vec2 q=fract(p)-.5;
  float r=vhash(cell+seed);
  float slope=(vhash(cell+seed+8.1)-.5)*.51;
  float signedDistance=q.y-q.x*slope-(r-.5)*.65;
  float footprint=max(.00001,fwidth(p.y)+abs(slope)*fwidth(p.x));
  float halfWidth=.0011+.002*r;
  float fade=1.-smoothstep(.018,.075,footprint);
  float coverage=1.-smoothstep(0.,halfWidth+footprint,abs(signedDistance));
  return coverage*min(1.,2.*halfWidth/footprint)*fade*(1.-smoothstep(.13,.46,abs(q.x)))*step(.32,r);
}
float surfaceWear(vec2 p){
  mat2 r=mat2(.8,.6,-.6,.8);
  return clamp(scratchLayer(p*vec2(.8,2.),.19)+scratchLayer(r*p*vec2(1.7,3.),.53)
        +scratchLayer(r*r*p*vec2(.66,1.32),.73)+scratchLayer(p*vec2(.37,5.),.87),0.,1.);
}
`;
