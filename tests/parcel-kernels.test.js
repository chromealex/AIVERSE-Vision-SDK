const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../warehouse/cluster-boxes.js'),'utf8');
const convolve=new Function(src+';return parcelConvolve')();
const {parcelTexture}=require('../warehouse/dense-count.js');

test('Grouped convolutions match scalar outputs at borders and partial groups',()=>{
  const data=n=>Float32Array.from({length:n},(_,i)=>Math.sin(i*2.7));
  for(const [size,stride,k,dilation] of [[19,1,1,1],[24,1,3,3],[28,2,3,1],[38,2,3,1],[14,1,3,2],[5,1,3,1]]){
    const c=3,n=5,side=size/stride,x=data(size*size*c);
    const weights=data(n*c*k*k),bias=data(n),expected=new Float32Array(n*side*side);
    for(let i=0;i<n;i++)for(let y=0;y<side;y++)for(let j=0;j<side;j++){
      let sum=bias[i],off=i*c*k*k;
      for(let z=0;z<c;z++)for(let r=0;r<k;r++)for(let t=0;t<k;t++){
        const a=y*stride+(r-(k>>1))*dilation,b=j*stride+(t-(k>>1))*dilation;
        const v=a<0||b<0||a>=size||b>=size?0:x[(z*size+a)*size+b];
        sum+=weights[off++]*v;
      }
      expected[(i*side+y)*side+j]=k===1?sum:Math.max(0,sum);
    }
    assert.deepEqual(convolve(x,size,c,[{stride,k,n,weights,bias,dilation}]),expected);
  }
});

test('Cached block histograms equal direct pixel sums on unaligned RGB and RGBA frames',()=>{
  for(const [w,h,c] of [[63,67,3],[121,83,4],[304,304,4]]){
    const data=Uint8Array.from({length:w*h*c},(_,i)=>(i*31^(i>>>5))&255);
    const values=parcelTexture(data,w,h,c),[mean,sd]=values;
    const expected=[],scale=Math.max(sd,12);
    for(const size of [8,16,32]){
      const bins=Array(64).fill(0),n=size*size;
      let blocks=0;
      for(let y=0;y+size<=h;y+=size/2)for(let x=0;x+size<=w;x+=size/2){
        let sum=0,sq=0,ink=0,light=0,colour=0;
        for(let j=y;j<y+size;j++)for(let i=x;i<x+size;i++){
          const p=(j*w+i)*c,r=data[p],g=data[p+1],b=data[p+2],a=(r+2*g+b)/4;
          sum+=a;sq+=a*a;colour+=Math.max(r,g,b)-Math.min(r,g,b);
          ink+=Number(a<mean-sd*.6);light+=Number(a>mean+sd);
        }
        const avg=sum/n,std=Math.sqrt(Math.max(0,sq/n-avg*avg))/scale;
        const tone=Math.max(0,Math.min(3,Math.floor(2+(avg-mean)/scale)));
        bins[16*tone+4*Math.min(3,Math.floor(std*3))+2*(colour/n<scale*.4)+(light>n*.08&&ink>n*.04)]++;
        blocks++;
      }
      expected.push(...bins.map(v=>v/blocks));
    }
    assert.deepEqual(values.slice(-192),expected);
  }
});

test('Spatial tables isolate stride and dilation and retain no frame data',()=>{
  const {run,cache}=new Function(src+';return {run:parcelConvolve,cache:parcelOffsetCache}')();
  const layer={stride:1,k:3,n:1,weights:Float32Array.of(0,0,0,0,0,1,0,0,0),bias:Float32Array.of(0)};
  for(const size of [10,10,10,10,...Array.from({length:28},(_,i)=>i+1),10]){
    for(const stride of size%2?[1]:[1,2]){
      for(const dilation of [1,2]){
        const x=Float32Array.from({length:size*size},(_,i)=>i+1+cache.size);
        const y=run(x,size,1,[{...layer,stride,dilation}]);
        const side=size/stride;
        for(let i=0;i<y.length;i++){
          const col=i%side*stride+dilation,row=Math.floor(i/side)*stride;
          assert.equal(y[i],col>=size?0:x[row*size+col]);
        }
        assert.ok(cache.size<=24);
      }
    }
  }
  assert.equal(cache.size,24);
});

test('Vector and restricted runtimes agree and clear frame scratch space',()=>{
  let attempts=0;
  const blocked={Module:class {constructor(){attempts++;throw new Error('restricted')}}};
  const load=wasm=>new Function('WebAssembly',src+';return {run:parcelConvolve,kernel:parcelVectorKernel}')(wasm);
  const fast=load(WebAssembly),slow=load(blocked);
  assert.ok(fast.kernel());
  const values=n=>Float32Array.from({length:n},(_,i)=>Math.sin(i*.735+1));
  for(const [channels,n,k] of [[3,8,3],[8,5,1],[32,32,3],[64,48,3]]){
    const x=values(19*19*channels),width=channels*k*k;
    const layers=[{stride:1,k,n,weights:values(width*n),bias:values(n)}];
    assert.deepEqual(fast.run(x,19,channels,layers),slow.run(x,19,channels,layers));
    const {buffer}=fast.kernel(),start=(8+n)*width+n;
    if(start+8*n<=buffer.length){
      assert.ok(buffer.subarray(0,width*8).every(v=>v===0));
      assert.ok(buffer.subarray(start,start+8*n).every(v=>v===0));
    }
  }
  assert.equal(attempts,1);
});
