'use strict';
// Orthographic software rasterizer. Depth and UV are affine in screen space.
// Keep this independent of WebGL availability on remote desktops.
function meshRaster(width,height,pixels){
 const depth=new Float32Array(width*height);
 function clear(){depth.fill(-Infinity);pixels.fill(0);}
 function triangle(A,B,C,ua,ub,uc,color,texture,scale){
  const ax=A[0],ay=A[1],bx=B[0]-ax,by=B[1]-ay,cx=C[0]-ax,cy=C[1]-ay;
  const det=bx*cy-by*cx;
  if(Math.abs(det)<1e-6||color[3]<=0)return;
  const x0=Math.max(0,Math.ceil(Math.min(ax,B[0],C[0])-.5)),x1=Math.min(width-1,Math.floor(Math.max(ax,B[0],C[0])-.5));
  const y0=Math.max(0,Math.ceil(Math.min(ay,B[1],C[1])-.5)),y1=Math.min(height-1,Math.floor(Math.max(ay,B[1],C[1])-.5));
  if(x1<x0||y1<y0)return;
  const bz=B[2]-A[2],cz=C[2]-A[2];
  const nx=(by*cz-bz*cy)*scale,ny=(bz*cx-bx*cz)*scale;
  const light=.68+.32*Math.abs((ny*.6+nx*.36-det*.7)/(Math.hypot(nx,ny,det)||1));
  const r=color[0]*light,g=color[1]*light,b=color[2]*light;
  const db=cy/det,dc=-by/det;
  for(let y=y0;y<=y1;y++){
   let wb=((x0+.5-ax)*cy-(y+.5-ay)*cx)/det,wc=((y+.5-ay)*bx-(x0+.5-ax)*by)/det;
   for(let x=x0;x<=x1;x++,wb+=db,wc+=dc){
    const wa=1-wb-wc;
    if(wa< -1e-7||wb< -1e-7||wc< -1e-7)continue;
    const pos=y*width+x,z=A[2]+bz*wb+cz*wc;
    if(z<=depth[pos])continue;
    let red=255,green=255,blue=255,a=color[3];
    if(texture){
     const u=wa*ua[0]+wb*ub[0]+wc*uc[0],v=wa*ua[1]+wb*ub[1]+wc*uc[1];
     const tx=Math.min(texture.w-1,Math.floor((u-Math.floor(u))*texture.w));
     const ty=Math.min(texture.h-1,Math.floor((v-Math.floor(v))*texture.h));
     const j=(ty*texture.w+tx)*4,t=texture.rgba;
     a*=t[j+3]/255;
     if(a<=0)continue;
     red=t[j];green=t[j+1];blue=t[j+2];
    }
    const i=pos*4;
    const back=(1-a)*pixels[i+3]/255,alpha=a+back;
    pixels[i]=(red*r*a+pixels[i]*back)/alpha;
    pixels[i+1]=(green*g*a+pixels[i+1]*back)/alpha;
    pixels[i+2]=(blue*b*a+pixels[i+2]*back)/alpha;
    pixels[i+3]=alpha*255;
    depth[pos]=z;
   }
  }
 }
 return {clear,triangle};
}

function meshRenderer(ctx,data,refresh,valid){
 const {faces,uv,materials,textures}=data;
 const maps=new Map(),keys=Object.keys(textures),counter=$('#meshMaps');
 let image,buffer,limited=0;
 const update=()=>{
  counter.textContent=keys.length?'贴图 '+maps.size+'/'+keys.length:'材质色';
  counter.title=limited?'部分贴图超出预览预算或无法解码，暂时显示材质色。构建仍使用原图。':'原始 UV · 预览单边最高 1024 px';
  if(limited)counter.textContent+=' · 部分缺图';
 };
 // Decode sequentially and cap the retained RGBA buffers at 32 MiB.
 async function load(){
  const scratch=document.createElement('canvas'),g=scratch.getContext('2d',{willReadFrequently:true});
  const max=Math.min(1024,Math.floor(Math.sqrt(8388608/keys.length)));
  for(const key of keys){
   if(!valid())return;
   try{
    if(!textures[key])throw Error('预算不足');
    const im=new Image();
    im.src='data:image/png;base64,'+textures[key];
    await im.decode();
    if(!valid())return;
    const k=Math.min(1,max/Math.max(im.naturalWidth,im.naturalHeight));
    const w=scratch.width=Math.max(1,Math.round(im.naturalWidth*k));
    const h=scratch.height=Math.max(1,Math.round(im.naturalHeight*k));
    g.drawImage(im,0,0,w,h);
    const rgba=g.getImageData(0,0,w,h).data;
    let blend=false;
    for(let i=3;i<rgba.length;i+=4)if(rgba[i]>0&&rgba[i]<255){blend=true;break;}
    maps.set(key,{w,h,rgba,blend});
   }catch{limited++;}
   delete textures[key];
   if(valid()){update();refresh();}
  }
 }
 update();load();
 const gray=[.29,.44,.46,1],green=[.33,.68,.55,1];
 const quads=[[0,1,3,2],[4,5,7,6],[0,2,6,4],[1,3,7,5],[0,1,5,4],[2,3,7,6]];
 function block(box,project,scale){
  const v=Array.from({length:8},(_,i)=>project([box[i&1?3:0],box[i&2?4:1],box[i&4?5:2]]));
  for(const [a,b,c,d] of quads){
   const color=a===2?green:gray;
   buffer.triangle(v[a],v[b],v[c],null,null,null,color,null,scale);
   buffer.triangle(v[a],v[c],v[d],null,null,null,color,null,scale);
  }
 }
 return function draw(screen,boxes,project,scale,show){
  const {width,height}=ctx.canvas;
  if(!image||image.width!==width||image.height!==height){
   image=ctx.createImageData(width,height);
   buffer=meshRaster(width,height,image.data);
  }
  buffer.clear();
  // The large base plane is represented by the ground grid.
  for(const box of boxes)if(box[4]>0)block(box,project,scale);
  const diffuse=materials.map(m=>show?maps.get(m[4]):null);
  const transparent=[];
  function drawFace(f){
   const [a,b,c,k]=f;
   buffer.triangle(screen[a],screen[b],screen[c],uv[a],uv[b],uv[c],materials[k],diffuse[k],scale);
  }
  for(const f of faces){
   const k=f[3];
   if(materials[k][3]<1||diffuse[k]?.blend)transparent.push(f);
   else drawFace(f);
  }
  const z=f=>screen[f[0]][2]+screen[f[1]][2]+screen[f[2]][2];
  transparent.sort((a,b)=>z(a)-z(b));
  for(const f of transparent)drawFace(f);
  ctx.putImageData(image,0,0);
 };
}
