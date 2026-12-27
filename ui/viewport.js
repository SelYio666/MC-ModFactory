'use strict';
// The editor and FactoryMotion use identical linear Euler tracks (X then Y then Z).
function poseAt(keys,t){
 if(!keys?.length)return [0,0,0];
 let a=keys[0];
 for(const b of keys){
  if(t<=b[0]){
   const f=a===b?0:(t-a[0])/(b[0]-a[0]);
   return a.slice(1).map((v,i)=>v+(b[i+1]-v)*f);
  }
  a=b;
 }
 return a.slice(1);
}
function transform([x,y,z],[a,b,c]){
 const cos=Math.cos,sin=Math.sin;
 [y,z]=[y*cos(a)-z*sin(a),y*sin(a)+z*cos(a)];
 [x,z]=[x*cos(b)+z*sin(b),z*cos(b)-x*sin(b)];
 return [x*cos(c)-y*sin(c),x*sin(c)+y*cos(c),z];
}
const plus3=(a,b)=>a.map((v,i)=>v+b[i]);
const rad=a=>a*Math.PI/180;
function geometry(model,clip,time){
 const nodes=model.bones||[{...model,id:'item',parent:'',pivot:[0,0,0]}];
 const world=new Map([['',v=>v]]), cubes=[],origins=[];
 nodes.forEach((node,bone)=>{
  const angles=plus3(poseAt(clip?.tracks[node.id],time),node.rotation||[0,0,0]).map(rad);
  const pivot=plus3(node.pivot,poseAt(clip?.positions?.[node.id],time));
  const scale=clip?.scales?.[node.id]?poseAt(clip.scales[node.id],time):[1,1,1];
  const parent=world.get(node.parent);
  const convert=v=>parent(plus3(transform(v.map((x,i)=>x*scale[i]),angles),pivot));
  world.set(node.id,convert);origins.push(convert([0,0,0]));
  node.boxes.forEach((box,index)=>{
   const pts=Array.from({length:8},(_,i)=>convert(box.at.map((a,k)=>a+((i>>k)&1)*box.size[k])));
   cubes.push({bone,index,pts,uv:box.faces,color:parseInt(box.color.slice(1),16)});
  });
 });
 return {cubes,origins};
}
// Orthographic software depth buffer, also used to pick the visible box.
function viewport(canvas,model,ui){
 const ctx=canvas.getContext('2d');
 let depth,ids,image,objects=[],scale,base;
 const textures=[];
 const sheets=model.sheets||(model.sheet?[{sheet:model.sheet}]:[]);
 sheets.forEach(({sheet},slot)=>{
  const source=new Image();
  source.onload=()=>{
   if(!canvas.isConnected)return;
   const surface=document.createElement('canvas'),w=surface.width=source.width,h=surface.height=source.height;
   const g=surface.getContext('2d');g.drawImage(source,0,0);
   textures[slot]=g.getImageData(0,0,w,h);
   render();
  };
  source.src='data:image/png;base64,'+sheet;
 });
 function render(){
  const r=canvas.getBoundingClientRect(), w=Math.max(1,Math.round(r.width)),h=Math.max(1,Math.round(r.height));
  if(!image||canvas.width!==w||canvas.height!==h){
   canvas.width=w;canvas.height=h;
   depth=new Float32Array(w*h);ids=new Int32Array(w*h);
   image=ctx.createImageData(w,h);
  }
  const {cubes,origins}=geometry(model,model.clips?.[ui.state],ui.t);
  objects=cubes;
  if(!base){
   const points=cubes.flatMap(b=>b.pts);
   const extremes=f=>[0,1,2].map(i=>points.reduce((v,p)=>f(v,p[i]),0));
   const lo=extremes(Math.min),hi=extremes(Math.max);
   base={center:hi.map((v,i)=>i===2?0:(v+lo[i])/2),height:Math.max(5,...hi.map((v,i)=>v-lo[i]))};
  }
  scale=Math.min(w*.77,h*(model.bones ? .70 : .78))/base.height*ui.zoom;
  const camera=v=>transform(transform(v,[0,ui.yaw,0]),[ui.pitch,0,0]);
  const project=p=>{
   const [x,y,z]=camera(p.map((v,i)=>v-base.center[i]));
   return [w/2+x*scale,h/2+y*scale,z];
  };
  depth.fill(Infinity);ids.fill(-1);image.data.fill(0);
  function triangle(a,b,c,r,g,bl,id,light,texture){
   const dx=b[0]-a[0],dy=b[1]-a[1],ex=c[0]-a[0],ey=c[1]-a[1],det=dx*ey-dy*ex;
   if(Math.abs(det)<.001)return;
   const x1=Math.max(0,Math.floor(Math.min(a[0],b[0],c[0]))),x2=Math.min(w,Math.ceil(Math.max(a[0],b[0],c[0])));
   const y1=Math.max(0,Math.floor(Math.min(a[1],b[1],c[1]))),y2=Math.min(h,Math.ceil(Math.max(a[1],b[1],c[1])));
   const pixels=image.data;
   for(let y=y1;y<y2;y++)for(let x=x1;x<x2;x++){
    const u=((x+.5-a[0])*ey-(y+.5-a[1])*ex)/det,v=((y+.5-a[1])*dx-(x+.5-a[0])*dy)/det;
    if(u<-.00001||v<-.00001||u+v>1.00001)continue;
    const z=a[2]+u*(b[2]-a[2])+v*(c[2]-a[2]),k=y*w+x;
    if(z>depth[k]+.00001)continue;
    if(a.length>3 && texture){
     const sample=(i,n)=>Math.min(n-1,Math.max(0,Math.floor((a[i]+u*(b[i]-a[i])+v*(c[i]-a[i]))*n/16)));
     const at=4*(sample(3,texture.width)+sample(4,texture.height)*texture.width);
     if(texture.data[at+3]<26)continue;
     r=texture.data[at]*light;g=texture.data[at+1]*light;bl=texture.data[at+2]*light;
    }
    depth[k]=z;ids[k]=id;
    pixels[k*4]=r;pixels[k*4+1]=g;pixels[k*4+2]=bl;pixels[k*4+3]=255;
   }
  }
  const faces={north:[1,3,2,0],south:[4,6,7,5],up:[0,4,5,1],down:[6,2,3,7],west:[0,2,6,4],east:[5,7,3,1]};
  cubes.forEach(({pts,color,uv},id)=>{
   const q=pts.map(project);
   for(const [side,corners] of Object.entries(faces)){
    const f=uv?.[side];
    if(uv&&!f)continue;
    const [d,c,b,a]=corners;
    const u=q[b].map((v,i)=>(v-q[a][i])/(i<2?scale:1)),v=q[d].map((v,i)=>(v-q[a][i])/(i<2?scale:1));
    const nx=u[1]*v[2]-u[2]*v[1],ny=u[2]*v[0]-u[0]*v[2],nz=u[0]*v[1]-u[1]*v[0];
    if(nz>=0)continue;
    const light=.66+.54*Math.max(0,(-nx*.34-ny*.76-nz*.56)/Math.hypot(nx,ny,nz));
    const rgb=[color>>16,color>>8&255,color&255].map(n=>n*light);
    const [A,B,C,D]=corners.map((idx,j)=>{
     if(!f)return q[idx];
     const k=(j+f[4]/90)%4;
     return [...q[idx],f[k<2?0:2],f[k===0||k===3?1:3]];
    });
    const texture=textures[f?.[5]||0];
    triangle(A,B,C,...rgb,id,light,texture);triangle(C,D,A,...rgb,id,light,texture);
   }
  });
  ctx.putImageData(image,0,0);
  ctx.save();ctx.globalCompositeOperation='destination-over';
  const line=(p,q,c)=>{ctx.strokeStyle=c;ctx.beginPath();ctx.moveTo(p[0],p[1]);ctx.lineTo(q[0],q[1]);ctx.stroke()};
  for(let i=-48;i<=48;i+=2){
   line(project([i,0,-48]),project([i,0,48]),i?'#35414a70':'#5685b37d');
   line(project([-48,0,i]),project([48,0,i]),i?'#35414a70':'#bd775773');
  }
  const floor=project([0,0,0]);
  ctx.fillStyle='#05091070';ctx.beginPath();ctx.ellipse(floor[0],floor[1],scale*6,scale*1.6,0,0,Math.PI*2);ctx.fill();ctx.restore();
  if(ui.guides){
   const sel=cubes.find(b=>b.bone===ui.bone&&b.index===ui.box);
   if(sel){
    const q=sel.pts.map(project);
    for(let i=0;i<8;i++)for(let k of [1,2,4])if(!(i&k))line(q[i],q[i|k],'#8effd8cc');
   }
   if(model.bones){
    const p=project(origins[ui.bone]);ctx.fillStyle='#ffcc70';ctx.beginPath();ctx.arc(p[0],p[1],4,0,Math.PI*2);ctx.fill();
   }
  }
  const center=[36,h-40];
  ['#fe8b79','#73deb0','#80abff'].forEach((color,i)=>{
   const vec=[0,0,0];vec[i]=i===1?-19:19;
   const dir=camera(vec);line(center,plus3(center,dir),color);
   ctx.fillStyle=color;ctx.font='bold 10px monospace';ctx.fillText('XYZ'[i],center[0]+dir[0]*1.35-3,center[1]+dir[1]*1.35+3);
  });
 }
 let start;
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);start=[e.clientX,e.clientY,ui.yaw,ui.pitch]};
 canvas.onpointermove=e=>{
  if(!start)return;
  ui.yaw=start[2]+(e.clientX-start[0])*.009;
  ui.pitch=Math.max(-1.55,Math.min(1.55,start[3]-(e.clientY-start[1])*.009));render();
 };
 canvas.onpointercancel=()=>{start=null};
 canvas.onpointerup=e=>{
  if(start&&Math.hypot(e.clientX-start[0],e.clientY-start[1])<4){
   const b=objects[ids[Math.floor(e.offsetY)*canvas.width+Math.floor(e.offsetX)]];
   if(b)ui.pick(b.bone,b.index);
  }
  start=null;
 };
 canvas.onwheel=e=>{e.preventDefault();ui.zoom=Math.max(.3,Math.min(4,ui.zoom*Math.exp(-e.deltaY*.001)));render()};
 return {render,reset(){base=null;ui.zoom=1;ui.yaw=.48;ui.pitch=.23;render()}};
}
