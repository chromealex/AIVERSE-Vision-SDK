// Explicit 4:2:0 sampling control for the sorting and SLAM-2 review fixtures.
async function installNV12Control(page, fullRange, matrix='bt601') {
  await page.evaluate(({fullRange,matrix}) => {
    const video=document.querySelector('#beltVideo');
    let converted, time, applied=0;
    const draw=CanvasRenderingContext2D.prototype.drawImage;
    CanvasRenderingContext2D.prototype.drawImage=function(image,...args) {
      if(image===video && converted && time===video.currentTime && this.canvas.width===304 &&
         this.canvas.height===304 && args.length===4 && args[2]===304 && args[3]===304) {
        this.putImageData(converted,0,0);
        applied++;
        return;
      }
      return draw.call(this,image,...args);
    };
    window.prepareParcelTestRaster=async () => {
      const frame=new VideoFrame(video);
      const width=frame.codedWidth,height=frame.codedHeight,side=304;
      const planar=frame.format==='I420';
      const data=new Uint8Array(width*height*3/2);
      try {
        if ((!planar && frame.format!=='NV12') || width%2 || height%2 ||
            width!==video.videoWidth || height!==video.videoHeight)
          throw Error('Expected an uncropped even-sized 4:2:0 review frame: '+frame.format);
        const area=width*height;
        const layout=[{offset:0,stride:width},{offset:area,stride:planar?width/2:width}];
        if(planar) layout.push({offset:area*5/4,stride:width/2});
        await frame.copyTo(data,{layout});
      } finally {frame.close();}
      function bilinear(x,y,w,h,offset,stride) {
        x=Math.min(w-1,Math.max(0,x)); y=Math.min(h-1,Math.max(0,y));
        const l=Math.floor(x), t=Math.floor(y), a=x-l,b=y-t;
        const pitch=w*stride,row=offset+t*pitch, next=offset+Math.min(t+1,h-1)*pitch;
        const i=l*stride,j=Math.min(l+1,w-1)*stride;
        return (1-b)*((1-a)*data[row+i]+a*data[row+j])+b*((1-a)*data[next+i]+a*data[next+j]);
      }
      const coeff=matrix==='bt709'?[1.5748,.187324,.468124,1.8556]:[1.402,.344136,.714136,1.772];
      converted=new ImageData(side,side);
      for(let y=0;y<side;y++)for(let x=0;x<side;x++){
        const sx=(x+.5)*width/side,sy=(y+.5)*height/side;
        const ySample=bilinear(sx-.5,sy-.5,width,height,0,1);
        const luma=fullRange ? ySample : (ySample-16)*255/219;
        const chroma=(offset)=>bilinear(sx/2-.5,sy/2-.5,width/2,height/2,width*height+(planar?offset*width*height/4:offset),planar?1:2)-128;
        const gain=fullRange ? 1 : 255/224;
        const u=chroma(0)*gain,v=chroma(1)*gain,i=4*(y*side+x);
        converted.data[i]=luma+coeff[0]*v;
        converted.data[i+1]=luma-coeff[1]*u-coeff[2]*v;
        converted.data[i+2]=luma+coeff[3]*u;
        converted.data[i+3]=255;
      }
      time=video.currentTime;
      const before=applied;
      // The seek painted the browser raster at this timestamp; discard its cached numbered boxes.
      document.querySelector('#beltReset').click();
      if(applied!==before+1) throw Error('Expected one detector redraw using converted pixels');
    };
  },{fullRange,matrix});
}
module.exports={installNV12Control};
