'use strict';
const skillKinds={none:'无主动技能',sweep:'横扫 · 前方扇形',pulse:'震荡 · 周围一圈',heal:'治疗 · 自身'};
function skillFields(){
 const s=draft.skill;
 const text=combo('主手右键','skillType',skillKinds,s?.type||'none');
 const rows=s?number(s.type==='heal'?'恢复生命':'伤害','skill.power',s.power,.5,100,'any')+
  number('冷却时间 · 刻','skill.cooldown',s.cooldown,1,1200)+number('耐久消耗','skill.cost',s.cost,0,100)+
  (s.type==='heal'?'':number('半径 · 格','skill.radius',s.radius,1,12,'any'))+
  (s.type==='sweep'?number('扇形夹角 · 度','skill.angle',s.angle,10,180):''):'';
 return section('sword','武器技能',text+rows+`<p class="wide note">20 刻为 1 秒。主手对空右键施放。攻击技能只命中视线内的非同盟敌对生物，空挥也消耗耐久并进入冷却。满血时不会施放治疗。</p>`);
}
function editSkill(k,value){
 if(k==='skillType'){
  if(value==='none'&&draft.arts){toast('请先停用战技，再移除基础技能',true);draw();return}
  if(value==='none')delete draft.skill;
  else draft.skill={type:value,power:8,cooldown:80,cost:2,...(value!=='heal'?{radius:4}:{}),...(value==='sweep'?{angle:100}:{})};
  draw();return;
 }
 draft.skill[k.split('.')[1]]=value;
 refreshSkill();
}
function skillPanel(){
 if(kind!=='weapons'||!draft.skill)return '';
 return `<div class="card"><div class="cardtitle line"><h2>${ic('sword')}技能范围</h2><span id="skName" class="tag"></span></div><div id="skillMap"></div></div>`;
}
function refreshSkill(){
 const s=draft.skill, panel=$('#skillMap');
 if(!s||!panel)return;
 $('#skName').textContent=skillKinds[s.type].split(' · ')[0];
 const a=rad(Math.max(1,Math.min(180,s.angle||0))/2),r=Math.min(12,s.radius||1)*5+20;
 const shape=s.type==='sweep'?`<path d="M100 78 l${-r*Math.sin(a)} ${-r*Math.cos(a)} a${r} ${r} 0 0 1 ${2*r*Math.sin(a)} 0Z"/>`:
  `<circle cx="100" cy="78" r="${s.type==='pulse'?r:19}"/>`;
 panel.innerHTML=`<svg viewBox="0 0 200 156" aria-label="施放范围示意"><g stroke="#374047" fill="none">${[20,40,60].map(n=>`<circle cx="100" cy="78" r="${n}"/>`).join('')}<path d="M100 6v144 M21 78h158"/></g><g stroke="#6be3ae" fill="#56ddb233" stroke-width="1.6">${shape}</g><path d="M100 70l-6 14 6-3 6 3Z" fill="white"/></svg>
  <div class="line"><small>${s.type==='heal'?'恢复 '+Number(s.power)+' 点生命':Number(s.radius)+' 格 · '+Number(s.power)+' 伤害'}</small><small>冷却 ${Number(s.cooldown)/20} 秒</small></div>`;
}
function studioTabs(){
 const available=kind==='mobs'||kind==='weapons';
 return `<div class="tabs">${btn('edit','属性编辑','sliders','tab '+(view==='edit'?'on':''))}${available?btn('model',kind==='mobs'?'模型与动画':'立体模型','cube','tab '+(view==='model'?'on':'')):''}${kind==='weapons'?btn('combo','挥剑与连招','sword','tab '+(view==='combo'?'on':'')):''}${kind==='weapons'?btn('arts','战技工坊','plugin','tab '+(view==='arts'?'on':'')):''}${kind==='weapons'?btn('actions','进阶战技','fire','tab '+(view==='actions'?'on':'')):''}${btn('json','JSON 源码','code','tab '+(view==='json'?'on':''))}</div>`;
}
function modelView(tabs){
 const mob=kind==='mobs',model=draft.model;
 const acts=`<div class="row model-actions">${btn('loadModel','导入模型 / PNG / 动画','upload')}<input id="modelFile" type="file" accept=".json,.bbmodel,.png" multiple hidden style="display:none">${model?btn('exportModel','导出','code')+(mob?btn('geckoExport','导出动作'):'')+btn('removeModel','移除','trash','plain danger'):''}${btn('undo',index<0?'取消':'还原','','','id="undo"')}${btn('save',index<0?'创建资源':'保存更改','save','primary','id="save"')}</div>`;
 const area=`<div class="rig-layout"><div class="rig-left"><div class="card surface">
 <div class="line cardtitle"><h2>${ic('cube')}模型视图</h2><small id="rigCount"></small><div class="grow"></div>
 <button id="guides">辅助线</button><button id="resetCam">重置视角</button></div>
 <canvas id="viewport" aria-label="可旋转的三维模型"></canvas>
 <div class="line viewhelp"><small>拖动旋转 · 滚轮缩放 · 单击选取方块</small><code>16 px = 1 格</code></div></div>
 ${mob?'<div class="card" id="timeline"></div>':''}</div>
 <div class="rig-right"><div class="card" id="inspector"></div></div></div>`;
 main.innerHTML=`<div class="studio">${headline()}<div class="modeltabs">${tabs}${acts}</div>${model?area:
 `<div class="emptyRig card"><h2>${ic('cube')}创建${mob?'骨骼模型':'立体武器'}</h2><p class="note">从一个方块开始，套用可编辑的示例，或导入 .bbmodel、.geo.json、.model.json。外置原图请同时选择 PNG。生物可同时选择 .animation.json。</p><div class="row">${btn('blankModel','空白模型','plus')}${btn('sampleModel',mob?'使用守卫骨架':'使用短剑模型','cube','primary')}</div></div>`}</div>`;
 mark(dirty);
 const file=$('#modelFile');
 file.onchange=async()=>{try{await importModels([...file.files])}catch(e){error(e)}finally{file.value=''}};
 if(model)mountModel(model,mob);
}
function blankModel(){
 const box={at:[-2,-4,-2],size:[4,4,4],color:'#56DDB2'};
 if(kind==='weapons')return {boxes:[box]};
 const clip=()=>({length:40,tracks:{}});
 return {bones:[{id:'root',parent:'',pivot:[0,0,0],boxes:[box]}],clips:{idle:clip(),walk:clip(),attack:clip()}};
}
async function modelAction(act){
 if(act==='loadModel')return $('#modelFile').click();
 if(act==='exportModel'){
  const model=await api('model',{model:draft.model,group:kind});
  const url=URL.createObjectURL(new Blob([str(model)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download=(draft.id||'custom')+'.model.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);return;
 }
 if(act==='removeModel'){
  if(!confirm('移除自定义模型和对应动作并恢复默认外观？保存后生效。'))return;
  delete draft.model;
 }else{
  const owner=draft;
  const data=act==='blankModel'?blankModel():await api('model_default',{group:kind});
  if(owner!==draft||view!=='model')return;
  draft.model=data;
 }
 mark();draw();
}
let unmountRig;
function mountModel(model,mob){
 const canvas=$('#viewport'),panel=$('#inspector'),bar=$('#timeline');
 const nodes=mob?model.bones:[model];
 const ui={bone:mob?Math.max(0,nodes.findIndex(b=>b.id==='right_arm')):0,box:0,t:0,state:'idle',guides:false,zoom:1,yaw:.48,pitch:.23,
  pick(b,i){pause();ui.bone=b;ui.box=i;ui.guides=true;sync()}};
 const scene=viewport(canvas,model,ui),bone=()=>nodes[ui.bone],box=()=>bone().boxes[ui.box];
 let channel='tracks';
 const channels={tracks:'旋转 · 度',positions:'位移 · 像素',scales:'缩放 · 倍'};
 const clip=()=>model.clips[ui.state],frames=()=>clip()[channel]?.[bone().id]||[];
 const sample=t=>!frames().length&&channel==='scales'?[1,1,1]:poseAt(frames(),t);
 let playing=false,raf,prev=0;
 function pause(){playing=false;cancelAnimationFrame(raf);if($('#play'))$('#play').textContent='▶ 播放'}
 const observer=new ResizeObserver(()=>{if(canvas.isConnected)scene.render()});observer.observe(canvas);
 unmountRig=()=>{pause();observer.disconnect();unmountRig=null};
 function vec(name,id,values){
  return `<div class="vec"><small>${name}</small><div>${values.map((v,i)=>`<label>${'XYZ'[i]}<input type="number" step="${id==='rot'&&channel==='scales' ? .05:id==='rot'?1:.5}" data-vec="${id}" data-axis="${i}" value="${+v.toFixed(2)}"></label>`).join('')}</div></div>`;
 }
 function sync(){
  const b=bone(),q=box(),count=nodes.reduce((a,n)=>a+n.boxes.length,0);
  $('#rigCount').textContent=(mob?nodes.length+' 骨骼 · ':'')+count+' 方块';
  $('#guides').classList.toggle('enabled',ui.guides);
  panel.innerHTML=(mob?`<div class="rig-section"><div class="line"><h2>${ic('plugin')}骨骼层级</h2><button id="addBone">＋ 子骨骼</button></div>
   <div class="row"><select id="bone" aria-label="当前骨骼">${nodes.map((n,i)=>`<option value="${i}" ${i===ui.bone?'selected':''}>${n.parent?'↳ ':''}${esc(n.id)}${n.parent?'　· '+esc(n.parent):''}</option>`).join('')}</select>
   <button id="deleteBone" class="plain danger" title="删除叶骨骼" ${!ui.bone||nodes.some(n=>n.parent===b.id)?'disabled':''}>${ic('trash')}</button></div>
   ${vec('轴心 · 相对父骨','pivot',b.pivot)}${b.rotation?vec('静态旋转 · 度','rotation',b.rotation):''}</div>`:'')+
   `<div class="rig-section"><div class="line"><h2>${ic('cube')}方块</h2><button id="addBox">＋ 方块</button></div>
   ${q?`<div class="row"><select id="box" aria-label="当前方块">${b.boxes.map((v,i)=>`<option value="${i}" ${i===ui.box?'selected':''}>方块 ${i+1}　·　${v.size.join(' × ')}</option>`).join('')}</select>
   <button id="copyBox" class="plain" title="复制方块">${ic('copy')}</button><button id="deleteBox" class="plain danger" title="删除方块" ${count===1?'disabled':''}>${ic('trash')}</button></div>
   ${vec('起点 · 像素','at',q.at)}${vec('尺寸 · 像素','size',q.size)}
   ${q.faces?sheetPanel(model,q):`<div class="row"><input id="boxColor"  type="color" aria-label="方块颜色" value="${q.color}"><code id="boxHex">${q.color}</code><div class="grow"></div>
   ${[...new Set(nodes.flatMap(n=>n.boxes.map(v=>v.color)))].slice(0,8).map(c=>`<button class="paintpick" data-paint="${c}" style="background:${c}" title="${c}"></button>`).join('')}</div>`}`:'<small>空骨骼可以作为子骨骼的旋转支点。</small>'}</div>`+
   (mob?`<div class="rig-section"><div class="line"><h2>${ic('sliders')}关键帧</h2><span class="tag" id="frameType"></span></div>
   <select id="channel" aria-label="变换通道">${options(channels,channel)}</select>${vec('当前向量','rot',sample(ui.t))}
   <div class="row"><button id="setKey" class="enabled">写入关键帧</button><button id="dropKey">删除帧</button></div>
   <small>修改向量会自动写入当前刻。</small></div>`:'<div class="rig-section"><p class="note">坐标以底部中心为原点，负 Y 向上。立体模型会替换游戏中的手持和物品栏外观。</p></div>');
  if(mob)timeline();
  scene.render();
 }
 function setKey(rotation){
  const t=Math.round(ui.t),keys=frames().filter(k=>k[0]!==t);
  if(keys.length>=64){toast('每条轨道最多 64 帧',true);return}
  (clip()[channel]??={})[bone().id]=[...keys,[t,...rotation]].sort((a,b)=>a[0]-b[0]);
  mark();timeline();scene.render();
 }
 function at(t){
  ui.t=t;
  const rot=sample(t);
  $$('[data-vec=rot]').forEach((el,i)=>{if(document.activeElement!==el)el.value=+rot[i].toFixed(2)});
  const key=frames().some(f=>f[0]===t);
  $('#frameType').textContent=key?'已设帧':'插值';
  $('#dropKey').disabled=!key;
  $('#tick').value=Math.round(t);
  $('#timeText').textContent=Math.round(t)+' / '+clip().length+' 刻';
  scene.render();
 }
 function animate(ms){
  if(!playing||!canvas.isConnected)return;
  const t=ui.t+(ms-prev)/50;
  prev=ms;
  at(t%clip().length);raf=requestAnimationFrame(animate);
 }
 function timeline(){
  bar.innerHTML=`<div class="row"><button id="play" class="enabled">▶ 播放</button>
   <select id="motion" aria-label="动作">${options({idle:'待机',walk:'行走',attack:'攻击'},ui.state)}</select>
   <code id="timeText"></code><div class="grow"></div><small>时长</small><input id="duration" aria-label="时长刻数" type="number" min="2" max="400" value="${clip().length}"><small>刻</small></div>
   <div class="track"><input id="tick" type="range" aria-label="当前刻" min="0" max="${clip().length}" step="1"><div class="markers">${frames().map(f=>`<button style="left:${100*f[0]/clip().length}%" data-time="${f[0]}" title="跳到第 ${f[0]} 刻"></button>`).join('')}</div></div>
   <div class="line"><small>${esc(bone().id)}　·　${frames().length} 个关键帧</small><small>${ui.state==='attack'?'游戏内按挥臂进度播放':'循环 · 20 刻 / 秒'}</small></div>`;
  $('#play').onclick=()=>{if(playing){pause();at(Math.round(ui.t))}else{playing=true;prev=performance.now();$('#play').textContent='Ⅱ 暂停';raf=requestAnimationFrame(animate)}};
  $('#tick').oninput=e=>{pause();at(+e.target.value)};
  $('#motion').onchange=e=>{pause();ui.state=e.target.value;ui.t=0;sync()};
  $('#duration').onchange=e=>{
   pause();const len=+e.target.value;
   if(!Number.isInteger(len)||len<2||len>400||Object.keys(channels).flatMap(c=>Object.values(clip()[c]||{})).some(k=>k.at(-1)[0]>len)){
    e.target.value=clip().length;return toast('时长应为 2–400 刻，不能短于最后一帧',true);
   }
   clip().length=len;ui.t=Math.min(ui.t,len);mark();timeline();
  };
  $$('[data-time]').forEach(el=>el.onclick=()=>{pause();at(+el.dataset.time)});
  at(ui.t);
 }
 function changed(){mark();sync()}
 panel.onfocusin=()=>{if(playing){pause();at(Math.round(ui.t))}};
 panel.oninput=e=>{
  const el=e.target,k=el.dataset.vec;
  if(el.dataset.uv){
   const [name,i]=el.dataset.uv.split('.');
   if(el.value!==''&&el.validity.valid){box().faces[name][i]=Number(el.value);mark();scene.render()}
   return;
  }
  if(el.id==='boxColor'){
   box().color=el.value.toUpperCase();$('#boxHex').textContent=box().color;mark();scene.render();return;
  }
  if(!k||!Number.isFinite(el.valueAsNumber))return;
  const v=el.valueAsNumber,i=+el.dataset.axis;
  if(k==='rot'){
   const a=sample(ui.t);a[i]=channel==='scales'?Math.min(8,Math.max(.01,v)):channel==='positions'?Math.min(64,Math.max(-64,v)):Math.min(360,Math.max(-360,v));setKey(a);return;
  }
  (k==='pivot'||k==='rotation'?bone():box())[k][i]=v;
  mark();scene.render();
 };
 panel.onchange=e=>{
  const el=e.target;
  if(el.dataset.uv){
   const [name,i]=el.dataset.uv.split('.');
   el.value=box().faces[name][i];
   if(i==='5')el.title=model.sheets[+el.value].name;
   return;
  }
  if(el.id==='channel'){pause();channel=el.value;sync();return}
  if(el.id==='bone')ui.pick(+el.value,0);
  if(el.id==='box')ui.pick(ui.bone,+el.value);
  if(el.dataset.vec&&el.value===''){sync();return}
  if(el.dataset.vec==='rot')el.value=+sample(ui.t)[+el.dataset.axis].toFixed(2);
  if(el.dataset.vec==='size')$('#box').selectedOptions[0].textContent='方块 '+(ui.box+1)+'　·　'+box().size.join(' × ');
 };
 panel.onclick=e=>{
  const el=e.target.closest('button');if(!el)return;
  const b=bone();pause();ui.t=Math.round(ui.t);
  if(el.dataset.paint){box().color=el.dataset.paint;changed();return}
  switch(el.id){
   case 'addBone':{
    if(nodes.length>=32)return toast('最多 32 根骨骼',true);
    const id=prompt('子骨骼 ID，以小写字母开头，使用小写字母、数字或下划线','bone_'+nodes.length);
    if(id===null)return;
    if(!/^[a-z][a-z0-9_]{0,47}$/.test(id)||nodes.some(n=>n.id===id)||['constructor','prototype'].includes(id))return toast('骨骼 ID 无效或已存在',true);
    nodes.push({id,parent:b.id,pivot:[0,0,0],boxes:[]});ui.bone=nodes.length-1;ui.box=0;break;
   }
   case 'deleteBone':
    if(!confirm('删除这根骨骼、它的方块和关键帧？'))return;
    for(const clip of Object.values(model.clips))for(const c of Object.keys(channels))if(clip[c])delete clip[c][b.id];
    nodes.splice(ui.bone,1);ui.bone=nodes.findIndex(n=>n.id===b.parent);ui.box=0;break;
   case 'addBox':case 'copyBox':{
    if(b.boxes.length>=64||nodes.reduce((a,n)=>a+n.boxes.length,0)>=128)return toast('方块已达上限',true);
    const next=el.id==='addBox'?{at:[-1,-2,-1],size:[2,2,2],color:box()?.color||'#56DDB2'}:clone(box());
    if((model.sheet||model.sheets)&&!next.faces)next.faces=Object.fromEntries(Object.keys(faceLabels).map(k=>[k,model.sheets?[0,0,16,16,0,0]:[0,0,16,16,0]]));
    if(el.id==='copyBox')next.at[0]+=1;
    b.boxes.push(next);ui.box=b.boxes.length-1;ui.guides=true;break;
   }
   case 'deleteBox':b.boxes.splice(ui.box,1);ui.box=Math.max(0,ui.box-1);break;
   case 'setKey':setKey(sample(ui.t));return;
   case 'dropKey':{
    const keys=frames().filter(f=>f[0]!==ui.t);
    if(keys.length)clip()[channel][b.id]=keys;else delete clip()[channel][b.id];break;
   }
   default:return;
  }
  changed();
 };
 $('#guides').onclick=()=>{ui.guides=!ui.guides;$('#guides').classList.toggle('enabled',ui.guides);scene.render()};
 $('#resetCam').onclick=()=>scene.reset();
 sync();
}
