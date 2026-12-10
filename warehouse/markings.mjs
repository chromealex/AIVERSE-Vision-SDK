// Floor albedo in UV space. The same pixels feed the offline GLB and the WebGL material.
// Row 0 is v=0 (positive Z on the top face of the slab).
export const WIDTH=4096,HEIGHT=3072;
export const colors=[[130,129,128],[255,191,34],[246,230,198]];
export function floorIndices(){
  const data=new Uint8Array(WIDTH*HEIGHT);
  function stripe(x,z,w,d,color,angle=0){
    const c=Math.cos(angle),s=Math.sin(angle);
    const dx=(Math.abs(w*c)+Math.abs(d*s))*.5,dz=(Math.abs(w*s)+Math.abs(d*c))*.5;
    const minX=Math.floor((.5+(x-dx)/54)*WIDTH),maxX=Math.ceil((.5+(x+dx)/54)*WIDTH);
    const minY=Math.floor((.5-(z+dz)/39)*HEIGHT),maxY=Math.ceil((.5-(z-dz)/39)*HEIGHT);
    for(let j=minY;j<maxY;j++)for(let i=minX;i<maxX;i++){
      const u=((i+.5)/WIDTH-.5)*54-x,v=(.5-(j+.5)/HEIGHT)*39-z;
      if(Math.abs(c*u-s*v)<w*.5&&Math.abs(s*u+c*v)<d*.5)data[j*WIDTH+i]=color;
    }
  }
  for(const z of [-14.45,-11.65,-7.65,-4.85,-.85,1.95,5.95,8.75,13.1])stripe(0,z,34.35,.073,1);
  for(const x of [-17.15,17.15,-20.4,20.4])stripe(x,0,.075,30,1);
  for(const z of [-15.6,12.95])for(let i=-13;i<14;i++)stripe(i*1.52,z,.75,.064,2);
  for(let j=0;j<10;j++)stripe(-1.9+j*2.08,13.23,.07,3.45,1);
  for(const x of [-21,21])for(let i=0;i<7;i++)stripe(x,4.7+i*.24,1.05,.1,1,.49);
  return data;
}
export function floorPixels(){
  const ids=floorIndices(), pixels=new Uint8Array(ids.length*4);
  for(let i=0;i<ids.length;i++){
    const c=colors[ids[i]];
    pixels[4*i]=c[0];pixels[4*i+1]=c[1];pixels[4*i+2]=c[2];pixels[4*i+3]=255;
  }
  return pixels;
}
