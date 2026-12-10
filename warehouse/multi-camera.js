// Map a marked floor quadrilateral to the common unit square. Corners are
// corresponding physical points in perimeter order, including mirrored views.
function floorMap(corners){
  if(!Array.isArray(corners)||corners.length!==4||corners.some(p=>!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite)))
    throw new TypeError('Four corresponding floor points required');
  const turns=corners.map(([x,y],i)=>{
    const [u,v]=corners[(i+1)%4],[a,b]=corners[(i+2)%4];
    return (u-x)*(b-v)-(v-y)*(a-u);
  });
  if(!turns.every(t=>Number.isFinite(t)&&Math.abs(t)>1e-8&&Math.sign(t)===Math.sign(turns[0])))
    throw new RangeError('Corners must form a convex floor area');
  function transform(from,to){
    const rows=[];
    from.forEach(([x,y],i)=>{
      const [u,v]=to[i];
      rows.push([x,y,1,0,0,0,-u*x,-u*y,u],[0,0,0,x,y,1,-v*x,-v*y,v]);
    });
    for(let i=0;i<8;i++){
      let k=i;
      for(let j=i+1;j<8;j++)if(Math.abs(rows[j][i])>Math.abs(rows[k][i]))k=j;
      [rows[i],rows[k]]=[rows[k],rows[i]];
      const pivot=rows[i][i];
      if(Math.abs(pivot)<1e-12)throw new RangeError('Degenerate calibration');
      rows[i]=rows[i].map(n=>n/pivot);
      for(let j=0;j<8;j++)if(j!==i){
        const scale=rows[j][i];
        rows[j]=rows[j].map((n,t)=>n-scale*rows[i][t]);
      }
    }
    const [a,b,c,d,e,f,g,h]=rows.map(r=>r[8]);
    return ([x,y])=>{
      const w=g*x+h*y+1;
      if(!Number.isFinite(w)||Math.abs(w)<1e-10)return null;
      const p=[(a*x+b*y+c)/w,(d*x+e*y+f)/w];
      return p.every(Number.isFinite)?p:null;
    };
  }
  const square=[[0,0],[1,0],[1,1],[0,1]];
  return {project:transform(corners,square),unproject:transform(square,corners)};
}

// One synchronized batch per instant. Input IDs must be session-local,
// unique within a camera and category, and stable while the object is visible.
function multiCamera({radius=.06,maxSkewMs=80,holdMs=800}={}){
  if(![radius,maxSkewMs,holdMs].every(Number.isFinite)||radius<=0||radius>1||maxSkewMs<0||holdMs<maxSkewMs)
    throw new RangeError('Invalid camera settings');
  const links=new Map(),known=new Map(),recent=new Map();
  let next=1,last=-Infinity;
  function reset(){links.clear();known.clear();recent.clear();next=1;last=-Infinity}
  function frame(views){
    if(!Array.isArray(views)||!views.length)throw new TypeError('Expected camera frames');
    const cameras=new Set(),keys=new Set(),rows=[];
    const result=views.map(({camera,ms,objects})=>{
      if(typeof camera!=='string'||!camera.trim()||cameras.has(camera)||!Number.isFinite(ms)||ms<0||!Array.isArray(objects))
        throw new TypeError('Invalid or repeated camera');
      cameras.add(camera);
      return {camera,ms,objects:objects.map(o=>{
        const {category,localId,point}=o;
        const key=JSON.stringify([camera,category,localId]);
        if(typeof category!=='string'||!category.trim()||!(Number.isSafeInteger(localId)||typeof localId==='string'&&localId.trim())||
           keys.has(key)||!Array.isArray(point)||point.length!==2||!point.every(Number.isFinite))throw new TypeError('Invalid observation');
        keys.add(key);
        const item={...o,globalId:null,state:'outside'};
        if(point.every(n=>n>=-1e-8&&n<=1+1e-8)){
          item.state='pending';rows.push({camera,category,key,point,item,neighbors:new Set()});
        }
        return item;
      })};
    });
    const stamps=result.map(v=>v.ms),now=Math.max(...stamps);
    if(now-Math.min(...stamps)>maxSkewMs)throw new RangeError('Unsynchronized frames');
    if(now<last)throw new RangeError('Reset the session before seeking backwards');
    last=now;
    for(const [key,r] of links)if(now-r.ms>holdMs)links.delete(key);
    for(const [id,r] of recent)if(now-r.ms>holdMs)recent.delete(id);
    for(const r of rows)r.id=links.get(r.key)?.id;
    const close=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])<=radius;
    for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++){
      const a=rows[i],b=rows[j];
      if(a.camera!==b.camera&&a.category===b.category&&close(a.point,b.point)){
        a.neighbors.add(b);b.neighbors.add(a);
      }
    }
    const seen=new Set(),groups=[];
    for(const r of rows){
      if(seen.has(r))continue;
      const group=new Set([r]);
      for(const q of group){seen.add(q);for(const n of q.neighbors)group.add(n)}
      const members=[...group],ids=new Set(members.map(q=>q.id).filter(Boolean));
      // Require pairwise agreement. One ambiguous observation must never
      // join two different objects through a chain of nearby detections.
      const certain=ids.size<=1&&members.every(q=>q.neighbors.size===members.length-1)
        &&new Set(members.map(q=>q.camera)).size===members.length;
      groups.push({members,id:ids.values().next().value,certain});
    }
    const claims=new Map();
    for(const g of groups)for(const r of g.members)if(r.id){
      const other=claims.get(r.id);
      if(other&&other!==g){other.certain=false;g.certain=false}
      claims.set(r.id,g);
    }
    // Short hand-off in the common floor area when the source view drops out.
    // Never use a location to override a simultaneous local observation.
    const handoffs=new Map();
    for(const g of groups){
      if(!g.certain||g.id)continue;
      const candidates=[...recent].filter(([id,r])=>!claims.has(id)&&now>r.ms&&
        g.members.every(m=>m.category===r.category&&!r.cameras.has(m.camera)&&close(m.point,r.point)));
      if(candidates.length>1){g.certain=false;continue}
      if(candidates.length){
        const id=candidates[0][0],other=handoffs.get(id);
        if(other){other.certain=false;g.certain=false}
        handoffs.set(id,g);g.id=id;
      }
    }
    for(const g of groups){
      if(!g.certain)continue;
      const id=g.id??next++;
      const category=g.members[0].category;
      if(!known.has(category))known.set(category,0);
      known.set(category,known.get(category)+(recent.has(id)?0:1));
      const point=[0,1].map(k=>g.members.reduce((v,r)=>v+r.point[k],0)/g.members.length);
      recent.set(id,{point,category,ms:now,cameras:new Set(g.members.map(r=>r.camera))});
      for(const r of g.members){
        links.set(r.key,{id,ms:now});
        r.item.globalId=id;r.item.state=g.members.length>1?'shared':'single';
      }
    }
    return result;
  }
  return {frame,reset,get total(){return next-1},count:category=>known.get(category)??0};
}
if(typeof module!=='undefined')module.exports={floorMap,multiCamera};
