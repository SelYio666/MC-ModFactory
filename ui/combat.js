'use strict';
function saveObject(data,file){
 const url=URL.createObjectURL(new Blob([str(data)],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);
}
async function importModels(files){
 const owner=draft,group=kind;
 if(!files.length)return;
 if(files.length>10||files.reduce((a,f)=>a+f.size,0)>4*1024*1024)throw Error('最多选十个文件，合计不超过 4 MiB');
 const images=files.filter(f=>/\.png$/i.test(f.name)),docs=files.filter(f=>!images.includes(f));
 if(images.length>8||docs.length<1||docs.length>2)throw Error('请选择一个模型，可附最多八张 PNG 和一份动画');
 if(new Set(images.map(f=>f.name.toLowerCase())).size<images.length)throw Error('外置 PNG 同名，请先重命名');
 const png=images.length?Object.fromEntries(await Promise.all(images.map(f=>new Promise((yes,no)=>{
  const r=new FileReader();r.onload=()=>yes([f.name,r.result.split(',')[1]]);r.onerror=()=>no(Error('无法读取 PNG'));r.readAsDataURL(f);
 })))):undefined;
 const data=await Promise.all(docs.map(async f=>JSON.parse((await f.text()).replace(/^\uFEFF/,''))));
 if(data.some(d=>!d||typeof d!=='object'||Array.isArray(d)))throw Error('文件内容应为模型或动画对象');
 const standalone=d=>d.animations&&!d.elements&&!d['minecraft:geometry'];
 if(data.length===2&&standalone(data[0]))data.reverse();
 const [doc,animation]=data;
 if(animation&&(!standalone(animation)||standalone(doc)))throw Error('请同时选择一个模型与一个 .animation.json 动画文件');
 const local=!!(doc.bones||doc.boxes);
 if(local&&animation)throw Error('请先导入本地模型，再单独导入动作');
 if(images.length&&!doc.elements)throw Error('原始 PNG 请与 .bbmodel 一起选择');
 const request={group,document:doc,animation,png,current:standalone(doc)?owner.model:undefined};
 let result;
 if(local)result={model:await api('model',{group,model:doc}),choices:[],selection:{},notes:[]};
 else {
  try{result=await api('convert',request)}
  catch(e){
   if(!doc.animations&&!animation)throw e;
   result=await api('convert',{...request,selection:{}});
   result.notes.unshift(e.message);
  }
 }
 if(owner!==draft||view!==(group==='characters'?'edit':'model'))return;
 const slots=group==='characters'?avatarClips:{idle:'待机',walk:'行走',attack:'攻击'};
 const choices=result.choices;
 let report=result;
 const summary=()=>{
  const m=report.model,bones=m.bones||[m],count=bones.reduce((a,b)=>a+b.boxes.length,0);
  $('#importInfo').textContent=(m.bones?bones.length+' 根骨骼 · ':'')+count+' 个方块 · '+(report.choices.length?Object.keys(report.selection).length+' 个动作已分配':'模型数据');
  $('#importNotes').innerHTML=report.notes.map(v=>`<p>${esc(v)}</p>`).join('');
 };
 dialog('导入模型与动画',`<p>${esc(files.map(f=>f.name).join(' + '))}</p><div class="importInfo" id="importInfo"></div>
 ${choices.length?`<div class="animSelect">${Object.entries(slots).map(([s,title])=>`<label>${title}<select data-map="${s}"><option value="">不导入</option>${choices.map(n=>`<option value="${esc(n)}" ${report.selection[s]===n?'selected':''}>${esc(n)}</option>`).join('')}</select></label>`).join('')}</div>`:''}
 <div id="importNotes"></div><p>${standalone(doc)?'仅替换已分配的动作，其他动作和方块保留。':'确认后替换当前模型草稿，原文件不会改动。'}点击保存更改后写入项目。</p>
 <div class="actions row"><div class="grow"></div>${btn('close','取消')}<button type="button" id="applyImport" class="primary">应用到草稿</button></div>`,true);
 summary();
 const button=$('#applyImport');
 for(const el of $$('[data-map]'))el.onchange=async()=>{
  const selection=Object.fromEntries($$('[data-map]').filter(el=>el.value).map(el=>[el.dataset.map,el.value]));
  button.disabled=true;
  const fields=$$('[data-map]');fields.forEach(e=>e.disabled=true);
  try{
   report=await api('convert',{...request,selection});
   if(!button.isConnected)return;
   $('#modal .err').textContent='';summary();button.disabled=false;
  }catch(e){error(e)}finally{fields.forEach(e=>e.disabled=false)}
 };
 button.onclick=()=>{
  if(standalone(doc)&&!Object.keys(report.selection).length)return error(Error('请至少指定一个动作槽'));
  if(owner!==draft)return;
  draft.model=report.model;if(group==='characters')resetHero();modal.close();mark();draw();
 };
}
function playerRig(){
 const block=(at,size,color)=>({at,size,color});
 const bone=(id,parent,pivot,...boxes)=>({id,parent,pivot,boxes});
 const navy='#24354D',coat='#3F6478',glove='#303F56',green='#55D6BA',skin='#EDBE8A',hair='#463437',gold='#F6BB65';
 const bones=[bone('body','',[0,-12,0],block([-4,-12,-2],[8,12,4],coat),block([-4,-3,-2.2],[8,2,5],navy),block([-1,-3,-2.5],[2,2,1],gold),
 block([-4,-12,-2.3],[8,2,5],green),block([1,-10,-2.4],[2,4,1],green)),
 bone('head','body',[0,-12,0],block([-4,-8,-4],[8,8,8],skin),block([-4.2,-8.5,-4.2],[8.4,3,8.4],hair),
 block([-4.2,-6,-4.2],[2,3,8.4],hair),block([-2.5,-4,-4.2],[1,1,1],navy),block([1.5,-4,-4.2],[1,1,1],navy))];
 for(const side of [-1,1]){
  bones.push(bone(side===-1?'arm':'off_arm','body',[side*6,-10,0],block([-2,-2,-2],[4,6,4],coat),block([-2,3,-2],[4,1,4],green),
   block([-2,4,-2],[4,4,4],skin),block([-2,7,-2],[4,3,4],glove),block([-2,7,-2.1],[4,1,1],gold)));
  bones.push(bone('leg'+side,'body',[side*2.15,0,0],block([-2,0,-2],[4,10,4],navy),block([-2,9,-3],[4,3,5],glove),block([-2,9,-3.2],[4,1,1],green)));
 }
 const sword=draft.model?.boxes||[block([-.5,-6,-.5],[1,6,1],hair),block([-3,-5,-1],[6,1,2],gold),block([-1.5,-14,-.5],[3,9,1],green),block([-.5,-16,-.6],[1,11,1],'#BFFFF4')];
 bones.push({id:'blade',parent:'arm',pivot:[0,8,2],rotation:[90,0,0],boxes:sword});
 return {bones,sheet:draft.model?.sheet,sheets:draft.model?.sheets,clips:{swing:{tracks:{arm:[]}}}};
}
let airTrack=false;
const editingAir=()=>airTrack&&!!draft.arts?.air;
async function comboAction(act){
 if(act==='exportCombo'){
  const data=await api('combo',{combo:editingAir()?draft.arts.air:draft.combo});
  saveObject(data,(draft.id||'weapon')+(editingAir()?'.air.combo.json':'.combo.json'));return;
 }
 if(act==='importCombo')return $('#comboFile').click();
 if(act==='removeCombo'){
  if(editingAir())return toggleAir();
  if(draft.arts)throw Error('请先在战技中停用战技，再移除地面连招');
  if(!confirm('移除连招和自定义挥剑，恢复普通攻击？'))return;
  delete draft.combo;
 }else{
  const owner=draft;
  const obj=await api('combo');
  if(owner!==draft||view!=='combo')return;
  if(act==='singleCombo')obj.steps=obj.steps.slice(0,1);
  draft.combo=obj;
 }
 mark();draw();
}
function comboView(tabs){
 const combo=editingAir()?draft.arts.air:draft.combo;
 const tools=`<div class="row model-actions">${btn('importCombo','导入','upload')}<input type="file" id="comboFile" accept=".json" hidden style="display:none">${combo?btn('exportCombo','导出','code')+btn('removeCombo','移除','trash','plain danger'):''}${btn('undo',index<0?'取消':'还原','','','id="undo"')}${btn('save',index<0?'创建资源':'保存更改','save','primary','id="save"')}</div>`;
 const layout=`<div class="rig-layout fight"><div class="rig-left"><div class="card surface">
 <div class="line cardtitle"><h2>${ic('sword')}挥剑预览</h2>${draft.arts?.air?`<select id="track" aria-label="编辑连招"><option value="ground">地面连招</option><option value="air" ${editingAir()?'selected':''}>空中连招</option></select>`:'<span class="tag">主手 · 左键</span>'}<div class="grow"></div><button id="playAll" class="enabled">▶ 连播</button><button id="resetCam">重置视角</button></div>
 <canvas id="viewport" aria-label="玩家持剑动画预览"></canvas>
 <div class="line viewhelp"><small>拖动旋转 · 滚轮缩放</small><code id="phase"></code></div></div><div class="card" id="timeline"></div></div>
 <div class="rig-right"><div class="card" id="comboPanel"></div></div></div>`;
 main.innerHTML=`<div class="studio">${headline()}<div class="modeltabs">${tabs}${tools}</div>${combo?layout:
 `<div class="emptyRig card"><h2>${ic('sword')}创建玩家主手动作</h2><p class="note">选择单段自定义挥剑，或从三段连招开始编辑。主手左键命中推进连招，可在战技工坊配置右键分支。</p><div class="row">${btn('singleCombo','单段挥剑','plus')}${btn('newCombo','三段连招','sword','primary')}</div></div>`}</div>`;
 mark(dirty);
 const file=$('#comboFile'),owner=draft;
 file.onchange=async()=>{
  try{
   if(!file.files[0])return;
   if(file.files[0].size>131072)throw Error('连招文件最大 128 KiB');
   const next=await api('combo',{combo:JSON.parse(await file.files[0].text())});
   if(owner!==draft||view!=='combo'||combo&&!confirm('替换当前连招草稿？'))return;
   if(editingAir())draft.arts.air=next;else draft.combo=next;mark();draw();
  }catch(e){error(e)}finally{file.value=''}
 };
 if($('#track'))$('#track').onchange=e=>{airTrack=e.target.value==='air';draw()};
 if(combo)mountCombo(combo);
}
function mountCombo(combo){
 const panel=$('#comboPanel'),bar=$('#timeline'),canvas=$('#viewport');
 const model=playerRig(),ui={yaw:-.75,pitch:.14,zoom:.94,t:0,state:'swing',guides:false,pick(){}};
 const scene=viewport(canvas,model,ui),steps=combo.steps;
 let i=0,mode=0,raf,prev;
 ui.t=steps[0].keys[Math.floor(steps[0].keys.length/2)][0];
 const step=()=>steps[i],pose=()=>poseAt(step().keys,ui.t);
 const observer=new ResizeObserver(()=>{if(canvas.isConnected)scene.render()});observer.observe(canvas);
 function stop(){
  mode=0;cancelAnimationFrame(raf);
  if($('#playAll'))$('#playAll').textContent='▶ 连播';
  if($('#play'))$('#play').textContent='▶ 单段';
 }
 unmountRig=()=>{stop();observer.disconnect();unmountRig=null};
 function at(time){
  const s=step();
  ui.t=Math.max(0,Math.min(time,s.length));
  model.clips.swing.tracks.arm=s.keys.map(([t,x,y,z])=>[t,x-24,y,z]);
  $('#tick').value=Math.round(ui.t);
  $('#timeText').textContent=Math.round(ui.t)+' / '+s.length+' 刻';
  $('#phase').textContent=(i+1)+' / '+steps.length+'　'+s.name+'　× '+s.multiplier;
  const angles=pose();
  $$('[data-joint]').forEach((el,axis)=>{if(el!==document.activeElement)el.value=+angles[axis].toFixed(2)});
  $('#dropKey').disabled=s.keys.length<2||!s.keys.some(k=>k[0]===ui.t);
  $('#frameType').textContent=s.keys.some(f=>f[0]===ui.t)?'已设帧':'插值';
  scene.render();
 }
 function buttons(){
  $('#playAll').textContent=mode===2?'Ⅱ 暂停':'▶ 连播';
  $('#play').textContent=mode===1?'Ⅱ 暂停':'▶ 单段';
 }
 function play(target){
  if(mode){stop();at(Math.round(ui.t));return}
  if(target===2){i=0;ui.t=0;sync()}
  mode=target;prev=performance.now();buttons();raf=requestAnimationFrame(anim);
 }
 function anim(ms){
  if(!mode||!canvas.isConnected)return;
  const t=ui.t+Math.min(100,ms-prev)/50;
  prev=ms;
  if(t>=step().length){
   if(mode===2){i=(i+1)%steps.length;ui.t=0;sync()}
   at(0);
  }else at(t);
  raf=requestAnimationFrame(anim);
 }
 function markers(){
  $('#keys').innerHTML=step().keys.map(k=>`<button style="left:${100*k[0]/step().length}%" data-time="${k[0]}" title="第 ${k[0]} 刻"></button>`).join('');
  $$('[data-time]').forEach(b=>b.onclick=()=>{stop();at(+b.dataset.time)});
 }
 function writeKey(a){
  const t=Math.round(ui.t),s=step(),keys=s.keys.filter(f=>f[0]!==t);
  if(keys.length>=24){toast('每段最多 24 帧',true);return}
  s.keys=[...keys,[t,...a]].sort((a,b)=>a[0]-b[0]);
  mark();markers();at(t);
 }
 function sync(){
  const s=step();
  panel.innerHTML=`<div class="rig-section"><div class="line"><h2>${ic('grid')}连招顺序</h2><button id="addStep" ${steps.length===8?'disabled':''}>＋ 新增段</button></div>
  <div id="steps">${steps.map((v,j)=>`<button data-stage="${j}" class="${i===j?'active':''}"><span>0${j+1}</span><b class="ell">${esc(v.name)}</b><div class="grow"></div><small>${v.length} 刻</small><code>×${v.multiplier}</code></button>`).join('')}</div>
  <div class="line"><small>衔接窗口 · 刻</small><input id="window" type="number" min="2" max="200" value="${combo.window}"></div></div>
  <div class="rig-section"><div class="line"><h2>${ic('sliders')}第 ${i+1} 段</h2><div class="grow"></div>
  <button id="earlier" ${i?'':'disabled'}>上移</button><button id="later" ${i===steps.length-1?'disabled':''}>下移</button>
  <button class="danger plain" id="removeStep" title="删除本段" ${steps.length>1?'':'disabled'}>${ic('trash')}</button></div>
  <input id="stepName" maxlength="30" aria-label="招式名称" value="${esc(s.name)}">
  <div class="row"><label>时长 · 刻<input type="number" id="length" min="2" max="80" value="${s.length}"></label><label>伤害倍率<input type="number" id="power" min=".1" max="5" step=".05" value="${s.multiplier}"></label></div></div>
  <div class="rig-section"><div class="line"><h2>${ic('sword')}主手旋转 · 度</h2><span class="tag" id="frameType"></span></div>
  <div class="vec"><div>${[0,1,2].map(n=>`<label>${'XYZ'[n]}<input type="number" data-joint="${n}" min="-360" max="360"></label>`).join('')}</div></div>
  <div class="row"><button id="setKey" class="enabled">写入关键帧</button><button id="dropKey">删除帧</button></div>
  <small>左键命中推进一段，超时或换武器后重置。动作预览不改变攻击冷却。</small></div>`;
  bar.innerHTML=`<div class="row"><button id="play" class="enabled">▶ 单段</button><b id="trackName">${esc(s.name)}</b><div class="grow"></div><code id="timeText"></code></div>
  <div class="track"><input id="tick" aria-label="当前刻" type="range" min="0" step="1" max="${s.length}"><div class="markers" id="keys"></div></div>
  <div class="line"><small>调整角度会自动写入当前刻</small><small>20 刻 / 秒</small></div>`;
  $('#tick').oninput=e=>{stop();at(+e.target.value)};
  $('#play').onclick=()=>play(1);
  buttons();markers();at(ui.t);
 }
 panel.onfocusin=()=>{if(mode){stop();at(Math.round(ui.t))}};
 panel.onclick=e=>{
  const b=e.target.closest('button');if(!b)return;
  stop();ui.t=Math.round(ui.t);
  if(b.dataset.stage!==undefined){i=+b.dataset.stage;ui.t=0;sync();return}
  switch(b.id){
   case 'addStep':steps.splice(i+1,0,{...clone(step()),name:'招式 '+(steps.length+1)});i++;break;
   case 'removeStep':steps.splice(i,1);i=Math.min(i,steps.length-1);break;
   case 'earlier':case 'later':{const j=i+(b.id==='earlier'?-1:1);[steps[i],steps[j]]=[steps[j],steps[i]];i=j;break}
   case 'setKey':writeKey(pose());return;
   case 'dropKey':step().keys=step().keys.filter(k=>k[0]!==ui.t);mark();markers();at(ui.t);return;
   default:return;
  }
  ui.t=0;mark();sync();
 };
 panel.oninput=e=>{
  const el=e.target,s=step(),v=el.valueAsNumber;
  if(el.id==='stepName'){
   s.name=el.value;$('#trackName').textContent=s.name;$('#steps .active b').textContent=s.name;mark();at(ui.t);return;
  }
  if(!Number.isFinite(v))return;
  if(el.dataset.joint!==undefined){
   const a=pose();a[+el.dataset.joint]=Math.max(-360,Math.min(360,v));writeKey(a);return;
  }
  if(el.id==='window')combo.window=v;
  else if(el.id==='power'){s.multiplier=v;$('#steps .active code').textContent='×'+v}
  else if(el.id==='length'&&Number.isInteger(v)&&v>=2&&v<=80){
   const keys=s.keys.map(k=>[Math.round(k[0]*v/s.length),...k.slice(1)]);
   if(new Set(keys.map(k=>k[0])).size!==keys.length)return;
   s.keys=keys;ui.t=Math.round(ui.t*v/s.length);s.length=v;
   $('#steps .active small').textContent=v+' 刻';$('#tick').max=v;markers();
  }else return;
  mark();at(ui.t);
 };
 panel.onchange=e=>{
  const el=e.target;
  if(el.id==='length'&&+el.value!==step().length){
   el.value=step().length;toast('时长需为 2–80 刻，并保证各关键帧不重叠',true);
  }
  if(el.dataset.joint!==undefined)el.value=+pose()[+el.dataset.joint].toFixed(2);
  if(el.id==='window')el.value=combo.window;
  if(el.id==='power')el.value=step().multiplier;
 };
 $('#playAll').onclick=()=>play(2);
 $('#resetCam').onclick=()=>{ui.yaw=-.75;ui.pitch=.14;ui.zoom=.94;scene.render()};
 sync();
}
