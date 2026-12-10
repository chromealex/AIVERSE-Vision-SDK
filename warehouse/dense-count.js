// Whole-frame regression for dense conveyor views. Discard spatial coordinates
// and retain only distributions of local contrast at several scales.
function parcelTexture(data,w,h,c=4){
  if(![3,4].includes(c)||!Number.isInteger(w)||!Number.isInteger(h)||w<32||h<32||data.length!==w*h*c)
    throw Error('Invalid dense parcel frame');
  const gray=new Float32Array(w*h),chroma=new Float32Array(w*h);
  let sum=0,sq=0;
  for(let i=0,k=0;i<gray.length;i++,k+=c){
    const r=data[k],g=data[k+1],b=data[k+2];
    const y=gray[i]=(r+2*g+b)/4;
    chroma[i]=Math.max(r,g,b)-Math.min(r,g,b);
    sum+=y;sq+=y*y;
  }
  const mean=sum/gray.length,sd=Math.sqrt(Math.max(0,sq/gray.length-mean*mean));
  const stats=[mean,sd];
  for(const src of [gray,chroma]){
    for(const step of [1,3,7,15,29]){
      let n=0,s=0,s2=0,corner=0,edge=0;
      const bins=new Uint32Array(8);
      for(let y=step;y<h-step;y+=3)for(let x=step;x<w-step;x+=3){
        const i=y*w+x,a=src[i],d=step*w;
        const dx=Math.abs(src[i+step]-src[i-step]),dy=Math.abs(src[i+d]-src[i-d]);
        const val=(dx+dy)/Math.max(12,sd);
        const change=Math.abs(4*a-src[i-step]-src[i+step]-src[i-d]-src[i+d])/Math.max(12,sd);
        bins[Math.min(7,Math.floor(Math.log2(1+change*24)))]++;
        corner+=Math.min(dx,dy)/Math.max(12,sd);edge+=Math.max(dx,dy)/Math.max(12,sd);
        s+=val;s2+=val*val;n++;
      }
      stats.push(s/n,s2/n,corner/n,edge/n);
      for(const b of bins)stats.push(b/n);
    }
  }
  // Printed labels, tape and folds contribute at different scales. Pool
  // block statistics over the entire image, independent of belt orientation.
  // Every block and half-block step is aligned to a 4-pixel grid.
  // Cache exact sums, including the two threshold counts, once per tile.
  const cols=Math.floor(w/4),rows=Math.floor(h/4);
  const tiles=new Float64Array(cols*rows*5);
  for(let y=0;y<rows;y++)for(let x=0;x<cols;x++){
    let sum=0,sq=0,ink=0,light=0,colour=0;
    for(let j=0;j<4;j++)for(let i=(4*y+j)*w+4*x,end=i+4;i<end;i++){
      const a=gray[i];
      sum+=a;sq+=a*a;colour+=chroma[i];
      ink+=Number(a<mean-sd*.6);light+=Number(a>mean+sd);
    }
    const p=(y*cols+x)*5;
    tiles[p]=sum;tiles[p+1]=sq;tiles[p+2]=ink;tiles[p+3]=light;tiles[p+4]=colour;
  }
  for(const size of [8,16,32]){
    const hist=new Float64Array(64),span=size/4;
    let blocks=0;
    for(let y=0;y<=rows-span;y+=span/2)for(let x=0;x<=cols-span;x+=span/2){
      let sum=0,sq=0,ink=0,light=0,colour=0;
      for(let j=y;j<y+span;j++)for(let i=(j*cols+x)*5,end=i+span*5;i<end;i+=5){
        sum+=tiles[i];sq+=tiles[i+1];ink+=tiles[i+2];light+=tiles[i+3];colour+=tiles[i+4];
      }
      const n=size*size,avg=sum/n,scale=Math.max(sd,12);
      const std=Math.sqrt(Math.max(0,sq/n-avg*avg))/scale;
      const tone=Math.max(0,Math.min(3,Math.floor(2+(avg-mean)/scale)));
      const texture=Math.min(3,Math.floor(std*3));
      const pale=Number(colour/n<scale*.4);
      const contrast=Number(light>n*.08&&ink>n*.04);
      hist[16*tone+4*texture+2*pale+contrast]++;
      blocks++;
    }
    for(const n of hist)stats.push(n/blocks);
  }
  return stats;
}
const parcelWeights=[5.5687283,0.00070535368,0.041772128,0.33455647,1.4866741,-3.8558066,0.9376298,-0.55245995,2.9134709,1.3984001,11.781801,-16.343163,-39.054953,-0.74340028,752.8897,0.66904989,0.41307931,3.1330874,0.71572245,-0.11731029,-6.470693,0.092873885,-3.8111814,7.9642451,6.841313,9.7596921,-1.347093,-0.12616592,-0.0024962702,-0.087528073,-0.20447845,-0.098342763,-12.745332,-9.2322644,0.18892894,0.052908773,1.2422689,9.5077356,9.7910392,-1.1712839,0.010198623,-0.67123678,-2.24306,-0.12258082,24.120478,-27.966841,-4.6135712,7.679139,-2.9576234,4.3004856,-5.9724894,-0.16468765,0.25862345,1.0887246,-1.0018062,-2.687832,11.786003,9.7057611,-10.446737,-6.6245213,0.22915209,3.6809284,-0.76763224,-0.41638535,-0.24974843,5.5547796,-1.1588554,-0.55677896,2.2700664,0.84699485,-3.6001655,4.5214779,7.2985963,-0.13211963,17.815926,-0.53476058,-0.096548239,-1.0269093,-0.80234283,-0.35758273,-2.9977126,2.5299626,2.0194959,9.0941712,9.6445712,-6.9773011,-13.813688,-0.055363864,0.0092976347,-0.6685207,-0.021729893,-0.29493132,-5.3246457,0.50188527,4.4057535,5.9843539,3.5638443,1.0116038,-6.3976514,-0.26998593,0.014330609,-1.8746511,-0.27051221,-0.4890024,3.490238,-0.21079458,-3.6988882,5.8309793,-1.9714018,-2.8329426,2.9366842,-0.051974025,0.038258716,-0.37850293,-0.043315324,-2.4508366,2.9789767,-1.206045,4.2059373,-3.987596,-0.41777663,-3.3120296,2.6864746,-4.0486262,0,0.70006489,0,8.5305161,0,-4.4069811,0,-68.087846,870.80056,-9.7407523,232.71478,122.40454,7.6310706,-11.778628,-290.59496,-0.14328892,0,0.15586331,0,8.3992156,-9.1934847,3.0615235,-35.143595,-37.686983,-25.337895,-10.176212,17.823351,-32.097602,12.595737,-23.280236,-13.034615,-1.9850809,0,-1.0779861,0,12.647552,-10.487024,-5.6240792,35.490404,23.330509,-4.0831006,-5.231094,7.3163327,-20.710295,12.966091,-60.876542,-47.162078,-0.13877732,0,-0.77320615,0,-10.081794,-125.30893,-19.848174,-126.04704,1.8368608,-53.848122,36.666179,-52.726032,12.801283,10.039173,118.01461,186.91868,-16.67532,0,0.97445703,0,-33.22567,0,28.341539,0,-17.143418,324.59434,-11.436596,-222.78211,-71.370752,6.407026,-13.742513,-88.810003,0.89734621,0,0.10757134,0,9.3950984,16.761326,2.9242621,34.873442,5.5493041,7.8950151,-29.0122,-27.969395,-5.1420325,2.4005376,-3.6332597,31.803176,-0.84779308,0,-1.2590203,0,-0.18519645,-19.366023,-3.0668599,-29.155879,-3.2369653,2.7924728,-31.633366,-4.5967154,6.5366972,2.6423307,-1.5428365,-10.067976,-16.345102,0,-15.509395,0,4.7972834,-128.84051,13.11356,-66.301048,-0.048549526,48.292164,-10.20092,17.581001,-3.591106,0.62541671,33.948156,-67.991037,19.066445,0,0.93764009,0,21.69882,0,11.788613,0,-26.819919,-108.12454,3.0031046,54.355372,60.529362,-13.266867,24.082532,17.139926,-3.820997,0,0.11257263,0,6.2568857,-0.011026514,0.41133741,11.785172,-1.522025,0.78724669,6.7531018,3.0100624,-9.5741145,1.2737501,11.037943,-7.9368853,3.8647134,0,-1.8317959,0,0.23350028,-0.85008376,3.2306132,12.193727,-7.3575249,-2.6267243,-1.9421523,5.7560403,0.80039491,-3.4694321,6.6574254,-3.1459007,-13.284752,0,-8.78243,0,-13.976464,-22.713666,26.911456,31.723354,-13.830232,-4.8190957,-2.9405711,30.825509,-0.45990513,-12.82886,-21.009699,-26.965426];
// Weights derived from factorypackage (2024), Package-Seg revised by
// Ultralytics, CC BY 4.0. See README for attribution and reproduction.
function denseParcelCount(data,w,h,c=4){
  const features=parcelTexture(data,w,h,c);
  if(features[1]<4)return 0;
  let count=parcelWeights[0];
  for(let i=0;i<features.length;i++)count+=features[i]*parcelWeights[i+1];
  return Math.max(0,Math.min(24,Math.round(count)));
}
if(typeof module!=='undefined')module.exports={parcelTexture,denseParcelCount};
