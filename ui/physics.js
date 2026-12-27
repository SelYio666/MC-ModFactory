'use strict';
// Render skinned animation targets first. A private native world returns rigid transforms and cloth nodes.
function meshDynamics(data, rot, mul) {
 const spec=data.simulation,session=data.session,buttons=['#meshHop','#meshStop','#meshReset'];
 const status=$('#meshStatus'),meter=$('#meshMeter'),enabled=$('#meshLive');
 const has=!!spec,ground=!!spec?.boxes.length;
 const terrain=$('#meshTerrain');
 terrain.disabled=!ground;
 terrain.value=ground?'flat':'none';
 const boxes=()=>enabled.checked?(spec?.terrains[terrain.value]||[]):[];
 const inv=([x,y,z,w])=>[-x,-y,-z,w];
 const plus=(a,b)=>a.map((v,i)=>v+b[i]),minus=(a,b)=>a.map((v,i)=>v-b[i]);
 const apply=(tr,v)=>plus(rot(tr.r,...v),tr.s);
 const rest=(spec?.bodies||[]).map(b=>{
  const [x,y,z]=b.rot.map(v=>v/2),s=Math.sin,c=Math.cos;
  return mul(mul([s(x),0,0,c(x)],[0,s(y),0,c(y)]),[0,0,s(z),c(z)]);
 });
 let native=!!session,dead=false,reset=true,carry=0,local=null,warning='',generation=0;
 function label(message){status.textContent=message;}
 enabled.disabled=!has;enabled.checked=has;
 const display=()=>{
  terrain.disabled=!ground||!enabled.checked;
  for(const b of buttons)$(b).disabled=!has||!enabled.checked;
  label(!has?'动作预览':!enabled.checked?'物理暂停':native?'Bullet 3.26 · 实时':'浏览器近似模拟');
  status.title=warning||(!native&&has?'弹簧与布料网格近似，游戏效果以所选引擎为准':'');
  meter.dataset.steps='0';meter.dataset.contacts='0';meter.dataset.engine='';meter.dataset.digest='';
  if(!has||!enabled.checked)meter.textContent='仅显示骨骼与表情';
  else meter.textContent='正在初始化';
 };
 display();
 const ctl=spec?.bodies.map((b,i)=>b.mode!==0&&b.bone>=0?i:-1).filter(i=>i>=0)||[];
 const controlled=new Map(ctl.map(i=>[spec.bodies[i].bone,i]));
 const fixed=spec?.soft.map(f=>new Set(f.pins));
 // Lightweight Verlet approximation for non-native hosts and Java-target projects.
 function estimate(poses,nodes,n){
  const scenery=boxes();
  // In fallback mode, project points out through the nearest box face.
  function project(x,margin){
   for(let i=0;i<x.length;i+=3)for(const box of scenery){
    let axis=-1,best=Infinity;
    for(let j=0;j<3;j++){
     const a=box[j]-margin-x[i+j],b=box[j+3]+margin-x[i+j];
     if(a>=0||b<=0){axis=-1;break;}
     const shift=-a<b?a:b;
     if(Math.abs(shift)<Math.abs(best)){best=shift;axis=i+j;}
    }
    if(axis!==-1)x[axis]+=best;
   }
  }
  const step=(p,goal,margin,k)=>{
   for(let i=0;i<goal.length;i++){
    const pos=p.x[i],v=(pos-p.last[i])*.973;
    p.x[i]=pos+v+(goal[i]-pos)*k-(i%3===1 ? .002725 : 0);
    p.last[i]=pos;
   }
   project(p.x,margin);
  };
  const init=x=>({x:[...x],last:[...x]});
  const target=ctl.flatMap(i=>poses.slice(i*7,i*7+3));
  if(reset||!local){
   local={b:init(target),ticks:0,cloth:nodes.map((a,i)=>{
    const f=spec.soft[i],edges=[],seen=new Set();
    function add(j,k){
     const key=Math.min(j,k)*a.length+Math.max(j,k);
     if(j===k||seen.has(key))return;
     seen.add(key);
     j*=3;k*=3;
     edges.push([j,k,Math.hypot(a[j]-a[k],a[j+1]-a[k+1],a[j+2]-a[k+2])]);
    }
    if(f.shape===1){for(let j=1;j<f.ids.length;j++)add(j-1,j);}
    else for(let j=0;j<f.faces.length;j+=3){
     const x=f.faces[j],y=f.faces[j+1],z=f.faces[j+2];
     add(x,y);add(y,z);add(z,x);
    }
    return {...init(a),edges};
   })};
  }
  const result=[...poses];
  for(let s=0;s<n;s++){
   local.ticks++;
   step(local.b,target,0,.07);
   local.cloth.forEach((p,i)=>{
    const goal=nodes[i],f=spec.soft[i],pins=fixed[i],x=p.x;
    const margin=Math.max(.001,f.margin);
    step(p,goal,margin,.002);
    for(let j=0;j<3;j++){
     for(const [u,v,len] of p.edges){
      const dx=x[u]-x[v],dy=x[u+1]-x[v+1],dz=x[u+2]-x[v+2];
      const f=.5*(1-len/(Math.hypot(dx,dy,dz)||1));
      x[u]-=f*dx;x[u+1]-=f*dy;x[u+2]-=f*dz;
      x[v]+=f*dx;x[v+1]+=f*dy;x[v+2]+=f*dz;
     }
     project(x,margin);
     for(const k of pins)for(let d=k*3;d<k*3+3;d++)x[d]=p.last[d]=goal[d];
    }
   });
  }
  ctl.forEach((id,k)=>{for(let j=0;j<3;j++)result[7*id+j]=local.b.x[3*k+j];});
  return {poses:result,nodes:local.cloth.map(p=>p.x),ticks:local.ticks};
 }
 async function frame(tr,points,order,dt){
  if(dead||!has||!enabled.checked)return;
  const version=generation,poses=[];
  spec.bodies.forEach((b,i)=>{
   const t=tr[b.bone];
   poses.push(...(t?apply(t,b.pos):b.pos),...(t?mul(t.r,rest[i]):rest[i]));
  });
  const nodes=spec.soft.map(f=>f.ids.flatMap(j=>points[j]));
  if(dt>.25)reset=true;
  carry=reset?0:carry+dt*60;
  const steps=Math.min(6,Math.floor(carry));carry%=1;
  let response;
  if(native){
   try{
    response=await api('physics_frame',{session,steps,poses,nodes,reset,terrain:terrain.value});
   }catch(e){
    if(dead)return;
    native=false;reset=true;warning='Bullet 预览不可用，已改用浏览器近似模拟。'+e.message;
    display();
   }
  }
  if(dead||generation!==version)return;
  if(!native)response=estimate(poses,nodes,steps);
  reset=false;
  const {poses:out,nodes:cloth,ticks,rigidHits,clothHits}=response;
  meter.textContent=native?`${ticks} 步 · 接触 ${rigidHits+clothHits} 次`:`${ticks} 步 · 简化约束`;
  meter.dataset.steps=String(ticks);meter.dataset.engine=native?'bullet':'browser';
  meter.dataset.digest=response.hash||'';
  meter.dataset.contacts=String((rigidHits||0)+(clothHits||0));
  const changes=[];
  for(const i of order){
   const t=tr[i],b=data.bones[i],inherited=changes[b[0]],k=controlled.get(i);
   if(k===undefined&&!inherited)continue;
   if(k===undefined){
    changes[i]=inherited;
    tr[i]={r:mul(inherited.r,t.r),s:apply(inherited,t.s)};
    continue;
   }
   const body=spec.bodies[k],rot1=mul(out.slice(7*k+3,7*k+7),inv(rest[k]));
   const anchor=body.mode===2?b.slice(1,4):body.pos;
   const goal=body.mode===2?apply(t,anchor):out.slice(k*7,k*7+3);
   const next={r:rot1,s:minus(goal,rot(rot1,...anchor))};
   const r=mul(rot1,inv(t.r));
   changes[i]={r,s:minus(next.s,rot(r,...t.s))};
   tr[i]=next;
  }
  return function applyCloth(vertices){
   spec.soft.forEach((f,i)=>{
    f.ids.forEach((id,k)=>{
     if(!fixed[i].has(k))vertices[id]=cloth[i].slice(3*k,3*k+3);
    });
   });
  };
 }
 return {frame,has,boxes,clear(){generation++;reset=true;local=null;display();},dispose(){
  if(!dead&&session)api('physics_release',{session}).catch(()=>{});
  dead=true;
 }};
}
