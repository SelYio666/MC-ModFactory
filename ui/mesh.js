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
   <label>物理模拟<select id="meshPhysics"><option value="full">刚体、关节与布料</option><option value="rigid">仅刚体与关节</option><option value="off">关闭物理</option></select></label>
   <div class="meshPhysicsRow">
    <label>物理引擎<select id="meshEngine"><option value="bullet">Bullet 3.26</option><option value="java">Java 兼容</option></select></label>
    <label>约束迭代<input type="number" id="meshIterations" value="14" step="1" min="4" max="48" title="Bullet 迭代次数，4 到 48"></label>
   </div>
   <div class="meshPhysicsInfo"><label><input id="meshGround" type="checkbox" checked>地形碰撞</label><small id="meshPlatform">Windows x64</small></div>
   <div class="meshChecks"><label><input id="meshIk" type="checkbox" checked>骨骼 IK</label><label><input id="meshExpressions" type="checkbox" checked>表情与形变</label></div>
   <label class="meshFallback"><input id="meshRepair" type="checkbox" checked> 自动修复缺失贴图</label>
   <details><summary>布料、路径与手动映射</summary>
   <label>自动布料 · 固定上沿<select id="meshCloth"><option value="">先预览模型，再选材质</option></select></label>
   <select id="meshMode" aria-label="转换内容"><option value="auto">按文件自动识别</option><option value="static">仅导入模型，忽略动作</option><option value="motionOnly">仅更新动作，忽略模型</option></select>
   <input id="meshPmx" placeholder="多个 PMX 时填写包内路径" aria-label="PMX 路径">
   <input id="meshVmd" placeholder="多个 VMD 时填写包内路径" aria-label="VMD 路径">
   <label>骨骼索引 · 可用编号代替同名目标<select id="meshBone" aria-label="查找 PMX 骨骼编号"></select></label>
   <textarea id="meshMap" rows="2" placeholder='{"VMD 骨名":"PMX 骨名或 #编号"}' aria-label="骨骼映射"></textarea>
   <textarea id="meshTextureMap" rows="2" placeholder='{"原贴图名":"包内新路径"}' aria-label="贴图映射"></textarea>
   <label class="meshFallback"><input id="meshFallback" type="checkbox"> 关闭修复后仍允许使用材质色</label></details>
   ${btn('mesh_convert','转换并预览','cube','primary')}
   <p>文件仅在本机处理，合计上限 32 MiB。导入 PMX 会替换角色已有的转换模型及动作。仅导入 VMD 可更新动作。已绑定时可直接调整模拟设置。</p>
   ${current.mesh?btn('mesh_remove','解除模型绑定','link','plain danger'):''}
  </section>
  <section class="meshPanel meshStage">
   <div class="meshTop"><strong id="meshLabel">读取网格中…</strong><span id="meshStatus" class="meshEyebrow">准备预览</span></div>
   <div class="meshCanvas"><canvas aria-label="网格与实时物理预览" id="meshCanvas"></canvas><small>拖动旋转 · 滚轮缩放</small>
    <output id="meshMaps"></output></div>
   <div class="meshLayers" aria-label="仅调整预览">
    <label><input type="checkbox" id="meshShowMap" checked>贴图</label>
    <label><input type="checkbox" id="meshSolve" checked>IK</label>
    <label><input type="checkbox" id="meshDeform" checked>SDEF / QDEF</label>
    <label><input type="checkbox" id="meshRig">骨架</label>
    <select id="meshTerrain" aria-label="地形碰撞预览"><option value="flat">平地</option><option value="slab">半砖</option><option value="stairs">楼梯</option><option value="wall">墙面</option><option value="none">无地形</option></select>
   </div>
   <div class="meshLiveBar"><label><input type="checkbox" id="meshLive" checked>实时物理</label>
    <button type="button" id="meshHop">跳跃</button><button type="button" id="meshStop">急停</button><button type="button" id="meshReset">复位</button>
    <output id="meshMeter">等待模型</output></div>
   <div class="meshPlay"><button id="meshPause" type="button">暂停</button><input aria-label="动作进度" id="meshSeek" min="0" max="1" step="0.001" value="0" type="range"><output id="meshTime">0 s</output></div>
   <div id="meshCounts"></div><div id="meshNotes" role="status"></div>
   <div class="meshBottom"><span id="meshNotice">等待转换</span>${btn('mesh_apply','确认绑定','tick','primary','id="meshSave" disabled')}</div>
  </section></div></div>`;
 $('#meshRole').onchange=e=>meshView(e.target.value);
 const invalidate=()=>{
  meshEpoch++;meshToken=null;$('#meshSave').disabled=true;
  $('#meshNotice').textContent='设置已变化，请重新转换';
 };
 $$('.meshSetup input, .meshSetup textarea, #meshClip, #meshMode, #meshPhysics, #meshEngine, #meshCloth').forEach(el=>el.oninput=invalidate);
 const syncPhysics=()=>{
  const off=$('#meshPhysics').value==='off',native=$('#meshEngine').value==='bullet';
  $('#meshEngine').disabled=$('#meshGround').disabled=off;
  $('#meshIterations').disabled=off||!native;
  $('#meshCloth').disabled=$('#meshPhysics').value!=='full';
  $('#meshPlatform').textContent=off?'模拟已关闭':native?'Win x64 · 其他系统用 Java':'Java 兼容模拟';
 };
 $('#meshPhysics').onchange=$('#meshEngine').onchange=syncPhysics;
 syncPhysics();
 for(const selector of ['#meshPhysics','#meshGround','#meshEngine','#meshIterations','#meshIk','#meshExpressions','#meshCloth']){
  $(selector).addEventListener('input',()=>{$('#meshPhysics').dataset.changed='1';});
 }
 const resetCloth=()=>{$('#meshCloth').replaceChildren(new Option('先预览模型，再选材质',''));};
 for(const selector of ['#meshMode','#meshPmx'])$(selector).addEventListener('input',resetCloth);
 $('#meshClip').onchange=()=>{
  if(current.mesh&&!$('#meshFiles').files.length&&!$('#meshRole').dataset.demo)meshAction('mesh_current').catch(error);
 };
 $('#meshFiles').onchange=e=>{delete $('#meshRole').dataset.demo;resetCloth();$('#meshNames').textContent=Array.from(e.target.files,f=>f.name).join(' · ')||'点击重新选择';};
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
 if(act==='mesh_demo'){
  $('#meshRole').dataset.demo='1';
  $('#meshFiles').value='';
  $('#meshNames').textContent='星芽 · 内置 PMX 和 VMD';
 }
 const current=act==='mesh_current', empty=!$('#meshFiles').files.length;
 const bound=P.characters.find(c=>c.id===role)?.mesh;
 const demo=act==='mesh_demo'||(act==='mesh_convert'&&empty&&(!bound||!!$('#meshRole').dataset.demo));
 const settings=act==='mesh_convert'&&empty&&!demo;
 const clip=$('#meshClip').value,physics=$('#meshPhysics').value;
 const params={role,clip,demo,height:Number($('#meshHeight').value),physics,settings_only:settings,
  engine:$('#meshEngine').value,solverIterations:Number($('#meshIterations').value),terrain:$('#meshGround').checked};
 if(!$('#meshIk').checked||bound)params.enableIk=$('#meshIk').checked;
 if(!$('#meshExpressions').checked||bound)params.enableExpressions=$('#meshExpressions').checked;
 const cloth=$('#meshCloth');
 if(act!=='mesh_demo'&&!cloth.disabled&&cloth.value!=='')params.cloth=Number(cloth.value);
 meshToken=null;$('#meshSave').disabled=true;$('#meshNotes').textContent='';
 $('#meshNotice').textContent='正在准备资源…';
 try{
  if(!current&&(!Number.isInteger(params.solverIterations)||params.solverIterations<4||params.solverIterations>48)){
   if($('#meshIterations').disabled)params.solverIterations=14;
   else throw Error('约束迭代次数应为 4 到 48 的整数');
  }
  if(!demo&&!current&&!settings){
   const files=[...$('#meshFiles').files];
   if(!files.length)throw Error('请选择模型、动作或 ZIP 文件');
   if(files.reduce((sum,f)=>sum+f.size,0)>33554432)throw Error('一次选择的文件总量上限为 32 MiB，较大的文件请用命令行转换');
   Object.assign(params,{static:$('#meshMode').value==='static',motion_only:$('#meshMode').value==='motionOnly',model:$('#meshPmx').value.trim(),motion:$('#meshVmd').value.trim(),repair:$('#meshRepair').checked,texture_map:JSON.parse($('#meshTextureMap').value.trim()||'{}'),fallback:$('#meshFallback').checked,aliases:JSON.parse($('#meshMap').value.trim()||'{}')});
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
  const a=r.features;
  if(current&&!r.legacy&&!$('#meshPhysics').dataset.changed){
   $('#meshPhysics').value=a.physics;$('#meshEngine').value=a.engine;
   $('#meshIterations').value=a.solverIterations;$('#meshGround').checked=a.terrain;$('#meshPhysics').onchange();
   $('#meshIk').checked=a.enableIk;$('#meshExpressions').checked=a.enableExpressions;
  }
  const pending=act==='mesh_demo'||current?'':cloth.value;
  cloth.replaceChildren(new Option('不新增布料',''));
  r.surfaces.forEach(({label,faces,soft},i)=>{
   const extra=soft&&String(i)!==pending?' · 已有柔体':'';
   const option=new Option(`${i} · ${label||'未命名'} · ${faces} 面${extra}`,String(i));
   option.disabled=!!extra||!faces;
   cloth.add(option);
  });
  cloth.value=pending;
  $('#meshLabel').textContent=demo?'星芽 · '+meshSlots[clip]+'示例':current?'当前绑定模型':'转换结果';
  $('#meshNotice').textContent=token?(settings?'仅更新模拟设置':r.model_replaced?'将替换模型与全部动作':'仅更新'+meshSlots[clip]+'动作'):'已绑定 · 构建时自动打包';
  $('#meshCounts').innerHTML=[['顶点',r.vertices],['三角面',r.triangles],['骨骼',r.bones],['材质',r.materials],['SDEF',a.sdef],['QDEF',a.qdef],
   ['IK 链',a.ik],['形变',a.morphs],['刚体',a.bodies],['关节',a.joints],['柔体',a.soft],['贴图',r.textures]].map(([k,v])=>`<div><b>${v.toLocaleString()}</b>${k}</div>`).join('');
  $('#meshBone').replaceChildren(...r.view.names.map((names,i)=>new Option('#'+i+' · '+[...new Set(names.filter(Boolean))].join(' / '),i)));
  const stats=Object.entries(r.animations).map(([k,v])=>`${meshSlots[k]||k} · ${v.tracks} 骨骼轨 · ${v.expressions} 表情轨 · ${v.switches} IK 轨`);
  if(r.legacy)r.warnings.unshift('旧版网格。请重导原始 PMX 以启用模拟。');
  $('#meshNotes').textContent=[stats.join('　')||'静态模型',...r.view.sampled?['预览仅抽样显示，构建保留完整网格。']:[],...r.warnings].join('\n');
  meshPreview(r.view,a.enableExpressions);
 }catch(e){
  if(active()){$('#meshNotice').textContent='未写入项目';$('#meshNotes').textContent=e.message;$('#meshLabel').textContent='转换未完成 · 保留上次画面';}
 }
}

// Small orthographic viewport. Skin the sampled triangles without external libraries.
function meshPreview(data,expressions){
 const canvas=$('#meshCanvas'),ctx=canvas.getContext('2d'),seek=$('#meshSeek'),toggle=$('#meshPause');
 const {clip,bones,points}=data, duration=clip?.duration||0;
 let angle=.56,pitch=.16,zoom=1,last=0,clock=0,playing=duration>0&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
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
  const dot=a.slice(4,8).reduce((s,x,i)=>s+x*b[i+4],0),theta=Math.acos(Math.min(1,Math.abs(dot)));
  const k=theta<.001?1-f:Math.sin((1-f)*theta)/Math.sin(theta),l=(dot<0?-1:1)*(theta<.001?f:Math.sin(f*theta)/Math.sin(theta));
  return a.slice(0,8).map((x,i)=>i<4?x+(b[i]-x)*f:x*k+b[i]*l);
 };
 const shapes=expressions?data.morphs:[],incoming=shapes.map(()=>0),sequence=[];
 for(const [kind,rows] of shapes)if(kind===0||kind===9)for(const [i] of rows)incoming[i]++;
 incoming.forEach((count,i)=>{if(!count)sequence.push(i);});
 for(const id of sequence){
  const [kind,rows]=shapes[id];
  if(kind===0||kind===9)for(const [i] of rows)if(!--incoming[i])sequence.push(i);
 }
 const expressionOffsets=()=>{
  const offsets=[],weights=shapes.map((_,id)=>{
   const frames=clip?.expressions?.[id];
   if(!frames)return 0;
   let lo=0,hi=frames.length-1;
   while(lo+1<hi){const i=(lo+hi)>>1;if(frames[i][0]<=clock)lo=i;else hi=i;}
   const [a,x]=frames[lo],[b,y]=frames[hi];
   return x+(y-x)*Math.max(0,Math.min(1,(clock-a)/(b-a||1)));
  });
  for(const id of sequence){
   const w=weights[id];if(!w)continue;
   const [kind,rows]=shapes[id];
   if(kind===0)for(const [i,f] of rows)weights[i]+=w*f;
   if(kind===9){
    const choice=rows[Math.round(Math.min(1,Math.max(w,0))*rows.length)-1];
    if(choice)weights[choice[0]]+=choice[1];
   }
   if(kind===1)for(const [i,x,y,z] of rows){
    const d=offsets[i]??=[0,0,0];
    d[0]+=w*x;d[1]+=w*y;d[2]+=w*z;
   }
  }
  return offsets;
 };
 const bounds=points.reduce((s,p)=>[Math.max(s[0],Math.hypot(p[0],p[2])),Math.max(s[1],p[1])],[.01,.01]);
 const live=meshDynamics(data,rot,multiply);
 const valid=()=>canvas.isConnected&&canvas===$('#meshCanvas')&&canvas.dataset.draw===id;
 const id=canvas.dataset.draw=String(meshEpoch);
 const check=$('#meshLive');
 let frame=null,changed=true,stress='',age=0,revision=0;
 const before=data.ik.filter(c=>!c.after),after=data.ik.filter(c=>c.after);
 const solve=$('#meshSolve'),advanced=$('#meshDeform'),maps=$('#meshShowMap'),rig=$('#meshRig');
 const drawMesh=meshRenderer(ctx,data,()=>{changed=true;},valid);
 for(const [ctrl,available] of [[maps,!!Object.keys(data.textures).length],[solve,!!data.ik.length],[advanced,!!Object.keys(data.deform).length]]){
  ctrl.checked=available;ctrl.disabled=!available;
 }
 rig.checked=false;
 rig.onchange=maps.onchange=()=>{changed=true;};
 solve.onchange=advanced.onchange=$('#meshTerrain').onchange=()=>reset();
 const pausedByDefault=matchMedia('(prefers-reduced-motion: reduce)').matches;
 if(live.has&&!pausedByDefault)playing=true;
 function reset(){
  revision++;frame=null;live.clear();stress='';age=0;last=0;changed=true;
 }
 function impulse(name){
  reset();stress=name;playing=true;
 }
 $('#meshHop').onclick=()=>impulse('hop');
 $('#meshStop').onclick=()=>impulse('stop');
 $('#meshReset').onclick=()=>{clock=0;angle=.56;pitch=.16;zoom=1;reset();};
 check.onchange=()=>{reset();if(check.checked)playing=true;};
 toggle.disabled=!duration&&!live.has;
 seek.disabled=!duration;
 toggle.onclick=()=>{playing=!playing;last=0;changed=true;};
 seek.oninput=()=>{playing=false;clock=Number(seek.value)*duration;reset();};
 canvas.onpointerdown=e=>canvas.setPointerCapture(e.pointerId);
 canvas.onpointermove=e=>{if(canvas.hasPointerCapture(e.pointerId)){angle+=e.movementX*.012;pitch=Math.min(1.2,Math.max(-.7,pitch+e.movementY*.01));changed=true;}};
 canvas.onwheel=e=>{e.preventDefault();zoom=Math.max(.4,Math.min(5,zoom*Math.exp(-e.deltaY*.001)));changed=true;};
 const animate=async(dt)=>{
  const current=revision;
  const transforms=[];
  const move=[0,0,0];
  if(stress==='hop')move[1]=Math.max(0,4*age*(.54-age))*Math.min(1,bounds[1]/1.8);
  if(stress==='stop'){
   // Move the whole avatar, then stop. The camera follows it horizontally.
   move[0]=Math.min(1,Math.max(0,(age-.15)/.21))*1.55;
  }
  const anim=bones.map((_,i)=>sample(clip?.tracks[i],clock));
  for(const [i,src,amount,rotation,translation] of data.grants){
   const out=anim[i],source=anim[src];
   if(translation)for(let j=1;j<4;j++)out[j]+=source[j]*amount;
   if(rotation){
    const sign=source[7]<0?-1:1;
    const a=Math.acos(Math.min(1,Math.abs(source[7])));
    const gain=sign*(a<1e-6?amount:Math.sin(a*amount)/Math.sin(a));
    const q=multiply(out.slice(4),[source[4]*gain,source[5]*gain,source[6]*gain,Math.cos(a*amount)]);
    const norm=Math.hypot(...q)||1;
    for(let j=0;j<4;j++)out[j+4]=q[j]/norm;
   }
  }
  for(const i of order){
   const [p,x,y,z]=bones[i],f=anim[i];
   const parent=transforms[p]||{r:[0,0,0,1],s:move};
   const r=multiply(parent.r,f.slice(4)),norm=Math.hypot(...r)||1;
   for(let j=0;j<4;j++)r[j]/=norm;
   const origin=rot(parent.r,x+f[1],y+f[2],z+f[3]),pivot=rot(r,x,y,z);
   transforms[i]={r,s:origin.map((v,j)=>v+parent.s[j]-pivot[j])};
  }
  const run=chains=>solve.checked&&chains.length?solveMeshIk(bones,order,transforms,chains,clip?.ikSwitch,clock):0;
  const active=run(before);
  const delta=expressionOffsets();
  const skin=(p,i)=>skinMeshPoint(p,advanced.checked?data.deform[i]:null,transforms,delta[i]);
  const raw=points.map(skin);
  const applyCloth=await live.frame(transforms,raw,order,dt);
  if(!valid()||current!==revision)return;
  const late=run(after);
  solve.title=solve.disabled?'当前模型未启用 IK':'当前启用 '+(active+late)+' / '+data.ik.length+' 条链';
  canvas.dataset.ik=String(active+late);
  const posed=late||applyCloth&&data.simulation.bodies.length?points.map(skin):raw;
  if(applyCloth)applyCloth(posed);
  frame={posed,move,transforms};
 };
 const render=async(dt)=>{
  // A camera move, resize or texture load must not update a paused cloth simulation.
  if(!frame||dt>0)await animate(dt);
  if(!frame||!valid())return;
  const {posed,move,transforms}=frame;
  const W=Math.max(1,Math.round(canvas.clientWidth*1.5)),H=Math.max(1,Math.round(canvas.clientHeight*1.5));
  const factor=zoom*Math.min(W*.38/bounds[0],H*.76/bounds[1]),cs=Math.cos(angle),sn=Math.sin(angle);
  if(canvas.width!==W)canvas.width=W;
  if(canvas.height!==H)canvas.height=H;
  const cp=Math.cos(pitch),sp=Math.sin(pitch);
  const project=([x,y,z])=>{
   x-=move[0];
   const d=z*cs-x*sn;
   return [W/2+(x*cs+z*sn)*factor,H*.485-((y-bounds[1]/2)*cp-d*sp)*factor,d*cp+y*sp];
  };
  const boxes=live.boxes();
  drawMesh(posed.map(project),boxes,project,factor,maps.checked);
  if(boxes.length){
   ctx.save();ctx.globalCompositeOperation='destination-over';
   const unit=bounds[1]/7;
   ctx.lineWidth=1;ctx.strokeStyle='#428b7870';ctx.beginPath();
   for(let i=-6;i<=6;i++)for(const axis of [0,1]){
    const shift=axis?0:move[0]%unit;
    const x=i*unit-shift,q=unit*6;
    const a=project([move[0]+(axis?-q:x),0,axis?x:-q]);
    const b=project([move[0]+(axis?q:x),0,axis?x:q]);
    ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1]);
   }
   ctx.stroke();ctx.restore();
  }
  if(rig.checked){
   const joints=bones.map(([,x,y,z],i)=>{
    const {r,s}=transforms[i];
    return project(rot(r,x,y,z).map((v,k)=>v+s[k]));
   });
   ctx.save();ctx.lineWidth=2;ctx.strokeStyle='#bbffffbf';ctx.beginPath();
   for(const i of order){
    const parent=bones[i][0];
    if(parent<0)continue;
    ctx.moveTo(...joints[parent].slice(0,2));ctx.lineTo(...joints[i].slice(0,2));
   }
   ctx.stroke();
   const handles=new Set(data.ik.map(c=>c.controller));
   joints.forEach(([x,y],i)=>{
    ctx.fillStyle=handles.has(i)?'#ffac46':'#62f3d1';
    ctx.beginPath();ctx.arc(x,y,handles.has(i)?6:2.6,0,Math.PI*2);ctx.fill();
   });
   ctx.restore();
  }
  $('#meshTime').textContent=duration?clock.toFixed(2)+' / '+duration.toFixed(2)+' s':'静态姿势';
  toggle.textContent=playing?'暂停':'播放';seek.value=clock/(duration||1);
 };
 async function tick(now){
  if(!valid()){live.dispose();return;}
  if(changed||!last||now-last>=32){
   const dt=playing&&last?Math.min((now-last)/1000,.1):0;
   if(playing){
    if(duration)clock=(clock+dt)%duration;
    age+=dt;
   }
   if(playing||changed||Math.round(canvas.clientWidth*1.5)!==canvas.width||Math.round(canvas.clientHeight*1.5)!==canvas.height){
    changed=false;
    try{await render(dt);}
    catch(e){
     live.dispose();
     if(valid())$('#meshStatus').textContent='预览失败 · '+e.message;
     return;
    }
   }
   last=now;
  }
  requestAnimationFrame(tick);
 }
 requestAnimationFrame(tick);
}
