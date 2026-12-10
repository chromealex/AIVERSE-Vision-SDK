// Fixed-seed training examples. Real evaluation clips are never read here.
module.exports=function packaging(add,random){
 const w=156,h=112;
 const colors=[[22,24,26],[45,48,50],[174,139,106],[197,169,143],[184,171,157],[221,219,207],[69,89,143],[116,91,77],[241,241,239],[224,231,236],[233,226,217],[255,253,251]];
 for(let i=0;i<96;i++){
  const rgb=Buffer.alloc(w*h*3),tone=colors[i%colors.length];
  const a=20+Math.floor(random()*30),b=10+Math.floor(random()*18);
  const x0=22+Math.floor(random()*(w-a-40)),y0=20+Math.floor(random()*(h-b-38));
  const belt=38+Math.floor(random()*105),light=.72+random()*.48;
  const edge=Math.floor(b*(.15+.15*random())),fold=i%3===0,sticker=i%4<2;
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
   const u=x-x0,v=y-y0;
   const box=u>=0&&u<a&&v>=0&&v<b;
   const shadow=u>1&&u<a+4&&v>2&&v<b+5;
   const grain=(random()-.5)*12;
   const seam=(x+Math.floor(y*.08))%23;
   const backing=belt+(i%3===0?10*Math.sin(x*.31):0)-(seam<2?17:0);
   for(let c=0;c<3;c++){
    let t=backing*(shadow ? .73 : 1);
    if(box){
     t=tone[c]*(v<edge?1.20:u>a*.8 ? .84 : 1);
     if(fold)t+=10*Math.sin(.63*u+.15*v);
     if(i%12>=8&&u>a*.25&&u<a*.76&&v>b*.06&&v<b*.94)t=[178,215,234][c]+random()*10;
     else if(sticker&&u>a*.2&&u<a*.47&&v>b*.35&&v<b*.65)t=u%4===0?118:231;
     if(i%5===0&&Math.abs(u-a*.54)<2)t=t*.6+60;
    }
    rgb[(y*w+x)*3+c]=Math.max(0,Math.min(255,Math.round(t*light+grain)));
   }
  }
  add(rgb,w,h,[[x0,y0,a,b]],.034);
 }
};
