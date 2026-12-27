'use strict';
let meshToken=null, meshEpoch=0;
const meshSlots={idle:'待机',walk:'行走',attack:'攻击',dodge:'闪避',charge:'蓄力',ultimate:'大招',entry:'切换技',link:'连携'};
function meshView(preferred){
 const list=P.characters;
 meshEpoch++;meshToken=null;
 if(!list.length){
  main.innerHTML='<h1>模型与动作转换</h1><p>先在项目中创建一个角色，再为它绑定 PMX 和 VMD。</p>'+btn('add','添加资源','plus','primary');
  return;
 }
 const current=list.find(x=>x.id===preferred)||list[0];
 main.innerHTML=`<div class="meshPage">
  <div class="meshHeader"><div><span class="meshEyebrow">PMX 2.0 / 2.1　·　VMD 0002</span><h1>模型与动作转换</h1></div>
  ${btn('mesh_demo','试用星芽示例','play')}</div>
  <div class="meshGrid"><section class="meshPanel meshSetup">
   <label>目标角色<select id="meshRole">${list.map(x=>`<option value="${esc(x.id)}" ${x.id===current.id?'selected':''}>${esc(x.name)} · ${esc(x.id)}</option>`).join('')}</select></label>
   <label class="meshDrop">${ic('upload')}<strong>选择本地文件</strong><span id="meshNames">PMX、VMD、贴图或 ZIP · 可多选</span><input type="file" multiple id="meshFiles" aria-label="选择本地模型与动作"></label>
   <div class="meshPair"><label>动作槽<select id="meshClip">${Object.entries(meshSlots).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>
   <label>身高 / 格<input id="meshHeight" type="number" min=".1" max="64" step=".05" value="1.8"></label></div>
   <details><summary>包内路径与骨骼映射</summary>
   <select id="meshMode" aria-label="转换内容"><option value="auto">按文件自动识别</option><option value="static">仅导入模型，忽略动作</option><option value="motionOnly">仅更新动作，忽略模型</option></select>
   <input id="meshPmx" placeholder="多个 PMX 时填写包内路径" aria-label="PMX 路径">
   <input id="meshVmd" placeholder="多个 VMD 时填写包内路径" aria-label="VMD 路径">
   <textarea id="meshMap" rows="2" placeholder='{"VMD 骨名":"PMX 骨名"}' aria-label="骨骼映射"></textarea>
   <label class="meshFallback"><input id="meshFallback" type="checkbox"> 缺图时使用材质颜色</label></details>
   ${btn('mesh_convert','转换并预览','cube','primary')}
   <p>文件仅在本机处理，合计上限 32 MiB。导入 PMX 会替换角色已有的转换模型及动作。单独导入 VMD 可更新一个动作槽。</p>
   ${current.mesh?btn('mesh_remove','解除模型绑定','link','plain danger'):''}
  </section>
  <section class="meshPanel meshStage">
   <div class="meshTop"><strong id="meshLabel">读取网格中…</strong><span class="meshEyebrow">本地预览</span></div>
   <div class="meshCanvas"><canvas aria-label="网格与骨骼动作预览" id="meshCanvas"></canvas><small>左右拖动旋转 · 显示材质色</small></div>
   <div class="meshPlay"><button id="meshPause" type="button">暂停</button><input aria-label="动作进度" id="meshSeek" min="0" max="1" step="0.001" value="0" type="range"><output id="meshTime">0 s</output></div>
   <div id="meshCounts"></div><div id="meshNotes" role="status"></div>
   <div class="meshBottom"><span id="meshNotice">等待转换</span>${btn('mesh_apply','确认绑定','tick','primary','id="meshSave" disabled')}</div>
  </section></div></div>`;
 $('#meshRole').onchange=e=>meshView(e.target.value);
 const invalidate=()=>{
  meshEpoch++;meshToken=null;$('#meshSave').disabled=true;
  $('#meshNotice').textContent='设置已变化，请重新转换';
 };
 $$('.meshSetup input, .meshSetup textarea, #meshClip, #meshMode').forEach(el=>el.oninput=invalidate);
 $('#meshClip').onchange=()=>{
  if(current.mesh&&!$('#meshFiles').files.length)meshAction('mesh_current').catch(error);
 };
 $('#meshFiles').onchange=e=>{$('#meshNames').textContent=Array.from(e.target.files,f=>f.name).join(' · ')||'点击重新选择';};
 meshAction(current.mesh?'mesh_current':'mesh_demo').catch(error);
}
async function meshAction(act){
 const role=$('#meshRole').value, epoch=++meshEpoch;
 const active=()=>kind==='mesh'&&epoch===meshEpoch&&$('#meshRole')?.value===role;
 if(act==='mesh_apply'||act==='mesh_remove'){
  if(act==='mesh_apply'&&!meshToken)return;
  if(!confirm(act==='mesh_apply'?$('#meshNotice').textContent+'，确认绑定？原配置会自动备份。':'解除绑定并恢复角色原外观？已保存的模型仍可通过备份恢复。'))return;
  const result=await api(act,{role,token:meshToken});
  if(!active())return;
  apply(result);tree();meshView(role);
  toast(act==='mesh_apply'?'已绑定，可构建并测试':'已恢复原外观');
  return;
 }
 const demo=act==='mesh_demo', current=act==='mesh_current';
 const clip=demo?'idle':$('#meshClip').value;
 const params={role,clip,demo,height:demo?1.8:Number($('#meshHeight').value)};
 meshToken=null;$('#meshSave').disabled=true;$('#meshNotes').textContent='';
 $('#meshNotice').textContent='正在准备资源…';
 try{
  if(!demo&&!current){
   const files=[...$('#meshFiles').files];
   if(!files.length)throw Error('请选择模型、动作或 ZIP 文件');
   if(files.reduce((sum,f)=>sum+f.size,0)>33554432)throw Error('一次选择的文件总量上限为 32 MiB，较大的文件请用命令行转换');
   Object.assign(params,{static:$('#meshMode').value==='static',motion_only:$('#meshMode').value==='motionOnly',model:$('#meshPmx').value.trim(),motion:$('#meshVmd').value.trim(),fallback:$('#meshFallback').checked,aliases:JSON.parse($('#meshMap').value.trim()||'{}')});
   params.files=await Promise.all(files.map(file=>new Promise((resolve,reject)=>{
    const r=new FileReader();r.onerror=()=>reject(Error('读取文件失败'));
    r.onload=()=>resolve({name:file.name,data:r.result.split(',')[1]});r.readAsDataURL(file);
   })));
  }
  if(!active())return;
  const {report:r,token}=await api(current?'mesh_current':'mesh_preview',params);
  if(!active())return;
  meshToken=token;
  $('#meshSave').disabled=!token;
  $('#meshLabel').textContent=demo?'星芽 · 待机示例':current?'当前绑定模型':'转换结果';
  $('#meshNotice').textContent=token?(r.model_replaced?'将替换模型与全部动作':'仅更新'+meshSlots[clip]+'动作'):'已绑定 · 构建时自动打包';
  $('#meshCounts').innerHTML=[['顶点',r.vertices],['三角面',r.triangles],['骨骼',r.bones],['材质',r.materials]].map(([k,v])=>`<div><b>${v.toLocaleString()}</b>${k}</div>`).join('');
  const stats=Object.entries(r.animations).map(([k,v])=>`${meshSlots[k]||k} · ${v.tracks} 轨 · ${v.keys} 关键帧`);
  $('#meshNotes').textContent=[stats.join('　')||'静态模型',...r.view.sampled?['预览仅抽样显示，构建保留完整网格。']:[],...r.warnings].join('\n');
  meshPreview(r.view);
 }catch(e){
  if(active()){$('#meshNotice').textContent='未写入项目';$('#meshNotes').textContent=e.message;$('#meshLabel').textContent='转换未完成 · 保留上次画面';}
 }
}

// Small orthographic viewport. Skin the sampled triangles without external libraries.
function meshPreview(data){
 const canvas=$('#meshCanvas'),ctx=canvas.getContext('2d'),seek=$('#meshSeek'),toggle=$('#meshPause');
 const {clip,bones,points,faces}=data, duration=clip?.duration||0;
 let angle=.32,last=0,clock=0,playing=duration>0&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
 const order=[],done=new Set();
 while(order.length<bones.length){
  const prev=order.length;
  bones.forEach(([p],i)=>{if(!done.has(i)&&(p<0||done.has(p))){done.add(i);order.push(i);}});
  if(prev===order.length)throw Error('骨骼层级错误');
 }
 const rot=([x,y,z,w],a,b,c)=>{
  const u=2*(y*c-z*b),v=2*(z*a-x*c),t=2*(x*b-y*a);
  return [a+w*u+y*t-z*v,b+w*v+z*u-x*t,c+w*t+x*v-y*u];
 };
 const multiply=([a,b,c,d],[x,y,z,w])=>[d*x+a*w+b*z-c*y,d*y+b*w+c*x-a*z,d*z+c*w+a*y-b*x,d*w-a*x-b*y-c*z];
 const sample=(frames,t)=>{
  if(!frames)return [0,0,0,0,0,0,0,1];
  let lo=0,hi=frames.length-1;
  while(lo+1<hi){const i=(lo+hi)>>1;if(frames[i][0]<=t)lo=i;else hi=i;}
  const a=frames[lo],b=frames[hi],f=Math.max(0,Math.min(1,(t-a[0])/(b[0]-a[0]||1)));
  const dot=a.slice(4).reduce((s,x,i)=>s+x*b[i+4],0),theta=Math.acos(Math.min(1,Math.abs(dot)));
  const k=theta<.001?1-f:Math.sin((1-f)*theta)/Math.sin(theta),l=(dot<0?-1:1)*(theta<.001?f:Math.sin(f*theta)/Math.sin(theta));
  return a.map((x,i)=>i<4?x+(b[i]-x)*f:x*k+b[i]*l);
 };
 const bounds=points.reduce((s,p)=>[Math.max(s[0],Math.hypot(p[0],p[2])),Math.max(s[1],p[1])],[.01,.01]);
 const refresh=()=>{
  if(!canvas.isConnected||canvas!==$('#meshCanvas'))return;
  const W=canvas.width=Math.max(1,Math.round(canvas.clientWidth*1.5)),H=canvas.height=Math.max(1,Math.round(canvas.clientHeight*1.5));
  const factor=Math.min(W*.41/bounds[0],H*.81/bounds[1]),cs=Math.cos(angle),sn=Math.sin(angle);
  const transforms=[];
  for(const i of order){
   const [p,x,y,z]=bones[i],f=sample(clip?.tracks[i],clock);
   const parent=transforms[p]||{r:[0,0,0,1],s:[0,0,0]};
   const r=multiply(parent.r,f.slice(4)),origin=rot(parent.r,x+f[1],y+f[2],z+f[3]),pivot=rot(r,x,y,z);
   transforms[i]={r,s:origin.map((v,j)=>v+parent.s[j]-pivot[j])};
  }
  const v=points.map(p=>{
   let x=0,y=0,z=0;
   for(let j=3;j<11;j+=2){
    const w=p[j+1];if(!w)continue;
    const {r,s}=transforms[p[j]],t=rot(r,p[0],p[1],p[2]);
    x+=(t[0]+s[0])*w;y+=(t[1]+s[1])*w;z+=(t[2]+s[2])*w;
   }
   const d=z*cs-x*sn;
   return [W/2+(x*cs+z*sn)*factor,H*.51-(y-bounds[1]/2-d*.08)*factor,d+y*.08];
  });
  const depth=f=>v[f[0]][2]+v[f[1]][2]+v[f[2]][2];
  faces.sort((a,b)=>depth(a)-depth(b));
  for(const [a,b,c,r,g,blue,alpha] of faces){
   const A=v[a],B=v[b],C=v[c],x=B[0]-A[0],y=B[1]-A[1],z=(B[2]-A[2])*factor;
   const u=C[0]-A[0],h=C[1]-A[1],d=(C[2]-A[2])*factor;
   const nx=y*d-z*h,ny=z*u-x*d,nz=x*h-y*u;
   const light=255*(.66+.34*Math.abs((ny*.6+nx*.36-nz*.7)/(Math.hypot(nx,ny,nz)||1)));
   ctx.fillStyle=ctx.strokeStyle='rgba('+[r*light,g*light,blue*light,alpha].join(',')+')';
   ctx.beginPath();ctx.moveTo(A[0],A[1]);ctx.lineTo(B[0],B[1]);ctx.lineTo(C[0],C[1]);ctx.closePath();ctx.fill();ctx.lineWidth=.75;ctx.stroke();
  }
  $('#meshTime').textContent=clock.toFixed(2)+' / '+duration.toFixed(2)+' s';
  toggle.textContent=playing?'暂停':'播放';seek.value=clock/(duration||1);
 };
 const loop=now=>{
  if(!canvas.isConnected||canvas!==$('#meshCanvas'))return;
  if(!last||now-last>49){
   if(playing)clock=(clock+(last?(now-last)/1000:0))%duration;
   if(playing||!last||Math.round(canvas.clientWidth*1.5)!==canvas.width)refresh();
   last=now;
  }
  requestAnimationFrame(tick);
 };
 toggle.disabled=seek.disabled=!duration;
 toggle.onclick=()=>{playing=!playing;refresh();};
 seek.oninput=()=>{playing=false;clock=Number(seek.value)*duration;refresh();};
 canvas.onpointerdown=e=>canvas.setPointerCapture(e.pointerId);
 canvas.onpointermove=e=>{if(canvas.hasPointerCapture(e.pointerId)){angle+=e.movementX*.012;refresh();}};
 // Stop the previous drawing loop when a subsequent conversion reuses the same panel.
 const id=canvas.dataset.draw=String(meshEpoch);
 const tick=t=>{if(canvas.dataset.draw===id)loop(t);};
 requestAnimationFrame(tick);
}
