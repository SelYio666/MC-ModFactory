'use strict';
const bones20={head:'头部',body:'躯干',right_arm:'右臂',left_arm:'左臂',right_leg:'右腿',left_leg:'左腿'};
const clips20={idle:'待机',walk:'行走',attack:'攻击',dodge:'闪避',charge:'蓄力',ultimate:'大招'};
const effects20={power:'攻击增伤 %',guard:'受击减伤 %',heal:'击杀回血',energy:'命中回能',dodge:'解锁闪避',charge:'解锁蓄力',ultimate:'解锁大招'};
const limit20={power:40,guard:30,heal:10,energy:20,dodge:1,charge:1,ultimate:1};
let hero;
function resetHero(){hero={clip:'idle',channel:'tracks',part:'right_arm',t:0,node:0,playing:false,yaw:-.42,pitch:.12,zoom:1.09}}
function stopHero(){hero.playing=false}
const heroNum=(key,label,n,min,max)=>`<label>${label}<input type="number" step="1" min="${min}" max="${max}" data-hero="${key}" value="${esc(n)}"></label>`;
const heroText=(key,label,v,max=24,lock=false)=>`<label>${label}<input data-hero="${key}" maxlength="${max}" value="${esc(v)}" ${lock?'disabled':''}></label>`;
const heroSelect=(key,label,choices,v)=>`<label>${label}<select data-hero="${key}">${options(choices,v)}</select></label>`;
const heroColor=(key,label,v)=>`<label>${label}<div class="hcolor"><input type="color" data-hero="${key}" value="${esc(v)}"><code>${esc(v)}</code></div></label>`;
function heroMesh(sheet){
 const bones=[];
 function limb(id,pivot,at,size,u,v,ou,ov){
  const [w,h,d]=size;
  function layer(x,y,inflate){
   const face=(a,b,c,e)=>[(x+a+c)/4,(y+b)/4,(x+a)/4,(y+b+e)/4,0];
   return {at:at.map(n=>n-inflate),size:size.map(n=>n+2*inflate),color:draft.color,faces:{
    north:face(d,d,w,h),south:face(2*d+w,d,w,h),west:face(0,d,d,h),east:face(d+w,d,d,h),
    up:face(d,0,w,d),down:face(d+w,0,w,d)}};
  }
  bones.push({id,parent:'',pivot,boxes:[layer(u,v,0),layer(ou,ov,id==='head'?.42:.22)]});
 }
 limb('head',[0,-24,0],[-4,-8,-4],[8,8,8],0,0,32,0);
 limb('body',[0,-24,0],[-4,0,-2],[8,12,4],16,16,16,32);
 limb('right_arm',[-5,-22,0],[-3,-2,-2],[4,12,4],40,16,40,32);
 limb('left_arm',[5,-22,0],[-1,-2,-2],[4,12,4],32,48,48,48);
 limb('right_leg',[-1.9,-12,0],[-2,0,-2],[4,12,4],0,16,0,32);
 limb('left_leg',[1.9,-12,0],[-2,0,-2],[4,12,4],16,48,0,48);
 return {bones,clips:draft.poses,sheet};
}
function heroView(){
 const tab=(v,t,k)=>btn(v,t,k,'tab '+(view===v?'on':''));
 const tabs=tab('edit','角色设定','hero')+tab('poses','全身动作','sword')+tab('relay','切换与连携','swap')+tab('talents','技能树','plugin')+tab('hud','战斗 HUD','grid')+tab('json','JSON','code');
 const tools=btn('undo',index<0?'取消':'还原','','','id="undo"')+btn('save',index<0?'创建角色':'保存更改','save','primary','id="save"');
 main.innerHTML=`<div class="studio" id="hero">${headline()}<div class="modeltabs"><div class="tabs">${tabs}</div><div class="model-actions row">${tools}</div></div><div id="heroWork"></div></div>`;
 mark(dirty);
 const root=$('#heroWork');
 if(view==='json'){
  root.innerHTML=`<textarea id="raw" spellcheck="false" aria-label="角色 JSON">${esc(str(draft))}</textarea>`;
  return;
 }
 if(view==='talents'){talentPanel(root);return}
 const r=draft,h=r.hud,posing=view==='poses';
 const rig=r.model;
 if(view==='relay' && r.battle)hero.clip=relayClip(r,hero.move||'entry');
 if(!rig&&!Object.hasOwn(clips20,hero.clip))hero.clip='idle';
 const basic=(r.mesh?'<p class="artnote">已绑定 PMX。游戏优先显示转换模型。请在「模型与动作转换」查看网格与动作，此处预览原始外观。导出角色后请一并复制项目的 meshes 目录。</p>':'')+avatarPanel(r)+`<div class="card"><div class="line cardtitle"><h2>${ic('hero')}角色资料</h2><button id="roleImport">导入</button><button id="roleExport">导出</button></div>
 <div class="hfields">${heroText('name','角色名称',r.name)}${heroText('id','角色 ID',r.id,48,index>=0)}
 ${heroColor('color','服装主色',r.color)}${heroColor('hair','发色',r.hair)}</div>
 <div class="row hpad"><button id="uploadSkin">${ic('upload')}${r.skin?'替换':'导入'}皮肤</button>${r.skin?'<button id="resetSkin">恢复配色</button>':''}<a id="skinExport" download="${esc(r.id||'player')}.png">导出 PNG</a></div>
 <p class="artnote">${r.skin?'自定义皮肤优先。恢复配色后可使用主色和发色。':'使用自动配色，或导入 64 × 64 玩家皮肤。'}</p>
 <input hidden type="file" id="skinFile" accept=".png" style="display:none"><input hidden type="file" id="roleFile" accept=".json" style="display:none"></div>
 <div class="card"><div class="cardtitle line"><h2>${ic('sliders')}战斗与成长</h2></div><div class="hfields">
 ${heroNum('power','基础增伤 · %',r.power,0,50)}${heroNum('guard','基础减伤 · %',r.guard,0,40)}
 ${heroNum('startPoints','初始技能点',r.startPoints,0,99)}${heroNum('killsPerPoint','每点所需击杀',r.killsPerPoint,1,100)}
 ${heroNum('switchTicks','换人冷却 · 刻',r.switchTicks,5,600)}
 <label>技能树<button data-act="talents">${r.tree.length} 个节点　→</button></label></div>
 <p class="artnote">游戏内按 Y 依次换人，连携窗口外从末位恢复原玩家。按 K 学习技能，进度按角色保存。</p></div>`;
 const hud=`<div class="card"><div class="cardtitle line"><h2>${ic('grid')}面板布局</h2></div>
 <div class="hfields">${heroSelect('hud.anchor','屏幕锚点',{tl:'左上',tr:'右上',bl:'左下',br:'右下'},h.anchor)}${heroColor('hud.color','强调色',h.color)}
 ${heroNum('hud.x','横向边距',h.x,0,400)}${heroNum('hud.y','纵向边距',h.y,0,400)}
 ${heroNum('hud.width','面板宽度',h.width,120,300)}${heroNum('hud.alpha','背景不透明度 %',h.alpha,0,100)}</div></div>
 <div class="card"><div class="cardtitle line"><h2>${ic('sliders')}显示内容</h2></div>
 <div class="hudrows">${Object.entries({enabled:'启用战斗 HUD',health:'生命值与血条',energy:'能量条',points:'技能点与击杀进度',cooldown:'技能冷却与连携提示'}).map(([k,v])=>`<label>${v}<input type="checkbox" data-hero="hud.${k}" ${h[k]?'checked':''}></label>`).join('')}</div>
 <p class="artnote">预览使用示例数值。边距相对所选屏幕角计算，游戏内会限制在可见区域。</p></div>`;
 root.innerHTML=`<div class="heroCols"><div><div class="card"><div class="cardtitle row"><h2>${ic('hero')}角色预览</h2><div class="grow"></div><select aria-label="动作" id="clip20">${options(rig?avatarClips:clips20,hero.clip)}</select><button id="play20">▶ 播放</button><button id="cam20">复位</button></div>
 <div class="heroStage"><canvas id="viewport" aria-label="全身角色预览"></canvas><div id="hudDemo"></div></div>
 <div class="line viewhelp"><small>拖动旋转 · 滚轮缩放${posing?' · 点击身体选骨骼':''}</small><code id="time20"></code></div></div>
 ${posing?'<div class="card" id="timeBar20"></div>':`<div class="card team20"><div class="cardtitle line"><h2>${ic('swap')}切换顺序</h2><small>Y　·　${P.characters.length} / 8</small></div><div class="roster">${P.characters.map((c,i)=>`<button class="${i===index?'active':''}" data-team="${i}"><span>${i+1}</span>${esc(c.name)}</button>`).join('')}<button id="newRole" ${P.characters.length>=8?'disabled':''}>＋ 新建</button></div>
 ${index>=0?`<div class="row hpad"><small>调整当前角色的位置</small><div class="grow"></div><button id="prevRole" ${index===0?'disabled':''}>前移</button><button id="nextRole" ${index===P.characters.length-1?'disabled':''}>后移</button></div>`:''}</div>`}
 </div><div class="heroInspector">${view==='relay'?relayPanel(r):view==='hud'?hud:posing?'<div id="posePanel"></div>':basic}</div></div>`;
 if(!posing){
  for(const b of $$('[data-team]'))b.onclick=()=>{if(guard())select('characters',+b.dataset.team)};
  $('#newRole').onclick=async()=>{if(!guard())return;try{const next=await api('role_default');select('characters',-1,{...next,id:'',name:'新角色'})}catch(e){error(e)}};
  const reorder=async delta=>{
   try{
    ensureSaved();if(working)return;
    const project=clone(P),i=index+delta,rows=project.characters;
    [rows[i],rows[index]]=[rows[index],rows[i]];
    working=true;
    try{apply(await api('save',{project}));select('characters',i);toast('切换顺序已保存')}finally{working=false}
   }catch(e){error(e)}
  };
  if(index>=0){$('#prevRole').onclick=()=>reorder(-1);$('#nextRole').onclick=()=>reorder(1)}
 }
 if(view==='edit')mountAvatar(r);
 if(view==='relay')mountRelay(r);
 mountHero(r,posing);
}
function hud20(r){
 const h=r.hud,el=$('#hudDemo');
 if(!el)return;
 el.hidden=!h.enabled;
 const bar=(label,p,c)=>`<div>${label}</div><div class="meter20"><div style="width:${p}%;background:${c}"></div></div>`;
 el.innerHTML=`<b>${esc(r.name)}</b>${h.health?bar('HP　 16 / 20',80,'#ff8276'):''}${h.energy?bar(r.battle?'EN　 '+r.battle.start+' / '+r.battle.capacity:'EN　 62 / 100',r.battle?100*r.battle.start/Math.max(1,r.battle.capacity):62,h.color):''}${h.points?`<div>SP　 ${r.startPoints}　　 0 / ${r.killsPerPoint}</div>`:''}${h.cooldown?'<div>ULT  6s　 SW  0s</div>'+(r.battle?'<div>CD  1s　 V  0s</div><div>IN  0s　 LINK  2s</div>':''):''}`;
 const w=Math.min(Math.max(h.width,120),el.parentNode.clientWidth);
 Object.assign(el.style,{width:w+'px',color:h.color,background:`rgba(16,24,33,${h.alpha/100})`});
 const dx=Math.min(Math.max(0,h.x),el.parentNode.clientWidth-w),dy=Math.min(Math.max(0,h.y),el.parentNode.clientHeight-el.offsetHeight);
 Object.assign(el.style,{left:h.anchor.endsWith('l')?dx+'px':'auto',right:h.anchor.endsWith('r')?dx+'px':'auto',top:h.anchor.startsWith('t')?dy+'px':'auto',bottom:h.anchor.startsWith('b')?dy+'px':'auto'});
}
function bindHero(root,role,node,callback){
 root.querySelectorAll('[data-hero]').forEach(el=>{
  el.oninput=()=>{
   const [a,b]=el.dataset.hero.split('.'),target=a==='node'?node:a==='move'?role.battle[hero.move||'entry']:b?role[a]:role,k=b||a;
   const v=el.type==='checkbox'?el.checked:el.type==='number'?(el.value===''?null:+el.value):el.value;
   target[k]=v;
   if(el.type==='color')el.nextElementSibling.textContent=v.toUpperCase();
   mark();callback?.(el.dataset.hero,el);
  };
 });
}
function mountHero(r,posing){
 const ui=hero,canvas=$('#viewport');
 let scene,raf,prev,request=0,timer20;
 const rig=r.model,clips=rig?.clips||r.poses;
 const parts=rig?Object.fromEntries(rig.bones.map(b=>[b.id,b.id])):bones20;
 if(!Object.hasOwn(parts,ui.part))ui.part=Object.keys(parts)[0];
 const channels={tracks:['旋转','度',rig?-360:-180,rig?360:180],positions:['位移','像素',-64,64],scales:['缩放','倍',.01,8]};
 const missing=()=>({length:20,tracks:{}});
 const clip=()=>clips[ui.clip]||missing(),keys=()=>clip()[ui.channel]?.[ui.part]||[];
 const sample=()=>!keys().length&&ui.channel==='scales'?[1,1,1]:poseAt(keys(),ui.t);
 const editClip=()=>clips[ui.clip]??=missing();
 const maxTime=rig?400:120,maxKeys=rig?64:16;
 const render=()=>{
  ui.state=ui.clip;
  if(posing && rig){ui.guides=true;ui.bone=rig.bones.findIndex(b=>b.id===ui.part);ui.box=0}
  scene?.render();
  $('#time20').textContent=`${Math.floor(ui.t)} / ${clip().length} 刻`;
  $('#play20').textContent=ui.playing?'Ⅱ 暂停':'▶ 播放';
  if(posing){
   $('#scrub20').value=ui.t;
   const a=sample();
   for(const el of $$('[data-axis20]'))if(document.activeElement!==el)el.value=+a[+el.dataset.axis20].toFixed(ui.channel==='scales'?3:2);
   $('#cut20').disabled=!keys().some(k=>k[0]===ui.t);
  }
 };
 function pause(){ui.playing=false;cancelAnimationFrame(raf);ui.t=Math.round(ui.t)}
 function animate(t){
  if(!ui.playing||!canvas.isConnected)return;
  if(t-prev>=32){ui.t=(ui.t+Math.min(100,t-prev)/50)%clip().length;prev=t;render()}
  raf=requestAnimationFrame(animate);
 }
 function marks(){
  $('#marks20').innerHTML=keys().map(k=>`<button data-at20="${k[0]}" style="left:${100*k[0]/clip().length}%" title="第 ${k[0]} 刻"></button>`).join('');
  $$('[data-at20]').forEach(b=>b.onclick=()=>{pause();ui.t=+b.dataset.at20;render()});
 }
 function write(v){
  const [label,,lo,hi]=channels[ui.channel];
  if(!v.every(x=>Number.isFinite(x)&&x>=lo&&x<=hi))return toast(label+'范围 '+lo+' 至 '+hi,true);
  pause();
  const frames=keys().filter(k=>k[0]!==ui.t);
  if(frames.length>=maxKeys)return toast('每条轨道最多 '+maxKeys+' 帧',true);
  (editClip()[ui.channel]??={})[ui.part]=[...frames,[ui.t,...v]].sort((a,b)=>a[0]-b[0]);
  mark();marks();render();
 }
 function editor(){
  const [label,unit,lo,hi]=channels[ui.channel];
  $('#timeBar20').innerHTML=`<div class="line"><b>${avatarClips[ui.clip]}　/　${parts[ui.part]} · ${label}</b><small>点击菱形跳转关键帧</small></div><div id="marks20"></div><input aria-label="时间轴" type="range" min="0" max="${clip().length}" step="1" id="scrub20">`;
  $('#scrub20').oninput=e=>{pause();ui.t=+e.target.value;render()};
  $('#posePanel').innerHTML=`<div class="card"><div class="cardtitle line"><h2>${ic('plugin')}玩家骨骼</h2>${rig?`<select id="channel21" aria-label="变换通道">${options({tracks:'旋转',positions:'位移',scales:'缩放'},ui.channel)}</select>`:'<small>六部位 · XYZ</small>'}</div><div class="parts20">${Object.entries(parts).map(([k,v])=>`<button data-part20="${k}" class="${k===ui.part?'active':''}">${v} <small>${clip()[ui.channel]?.[k]?.length||0} 帧</small></button>`).join('')}</div></div>
  <div class="card"><div class="line cardtitle"><h2>${ic('sliders')}${parts[ui.part]} · ${label}</h2><label>时长 <input id="length20" type="number" min="2" max="${maxTime}" value="${clip().length}"> 刻</label></div>
  <div class="artfields">${[0,1,2].map(i=>`<label>${'XYZ'[i]} 轴 · ${unit}<input data-axis20="${i}" type="number" step="any" min="${lo}" max="${hi}"></label>`).join('')}</div>
  <div class="row hpad"><button id="set20" class="primary">写入关键帧</button><button id="cut20">删除帧</button></div>
  <p class="artnote">${rig?'编辑即写入当前刻。位移与旋转相对静止姿态，缩放以 1 为原尺寸。父骨变换会传递给子骨。':'修改角度即写入当前刻。删除全部帧后，该部位沿用原有姿势。头部角度叠加在视线方向上。'}</p></div>
  <div class="card"><div class="cardtitle line"><h2>播放规则</h2></div><p class="artnote">待机和行走循环播放。攻击按实际挥臂进度采样。闪避、蓄力和大招由相应武器战技触发，蓄力保持最后姿势，松开后结束。这里的动作不会改变伤害时机。</p></div>`;
  if(rig)$('#channel21').onchange=e=>{pause();ui.channel=e.target.value;editor();render()};
  $$('[data-part20]').forEach(b=>b.onclick=()=>{pause();ui.part=b.dataset.part20;editor();render()});
  $('#set20').onclick=()=>{pause();write(sample());editor();render()};
  $('#cut20').onclick=()=>{
   pause();const next=keys().filter(k=>k[0]!==ui.t);
   if(next.length)clip()[ui.channel][ui.part]=next;else delete clip()[ui.channel][ui.part];
   mark();editor();render();
  };
  for(const el of $$('[data-axis20]')){
   el.onfocus=()=>{pause();render()};
   el.oninput=()=>{
    if(el.value===''||!el.validity.valid)return;
    const a=sample();a[+el.dataset.axis20]=+el.value;write(a);
    $('.parts20 .active small').textContent=keys().length+' 帧';
   };
   el.onchange=()=>el.value=+sample()[+el.dataset.axis20].toFixed(ui.channel==='scales'?3:2);
  }
  $('#length20').onchange=e=>{
   pause();const n=+e.target.value,old=clip().length,next=clone(clip()),tracks=Object.keys(channels).flatMap(k=>Object.values(next[k]||{}));
   for(const frames of Object.values(tracks))for(const key of frames)key[0]=Math.round(key[0]*n/old);
   if(!Number.isInteger(n)||n<2||n>maxTime||tracks.some(a=>new Set(a.map(k=>k[0])).size!==a.length)){
    toast('时长需为 2–'+maxTime+' 刻，并避免关键帧重叠',true);e.target.value=old;return;
   }
   next.length=n;clips[ui.clip]=next;ui.t=Math.round(ui.t*n/old);mark();editor();render();
  };
  marks();
 }
 ui.pick=bone=>{if(posing){pause();ui.part=Object.keys(parts)[bone];editor();render()}};
 $('#clip20').onchange=e=>{pause();ui.clip=e.target.value;ui.t=0;if(posing)editor();render()};
 $('#cam20').onclick=()=>{Object.assign(ui,{yaw:-.42,pitch:.12,zoom:1.09});render()};
 $('#play20').onclick=()=>{
  if(ui.playing)pause();
  else {ui.playing=true;prev=performance.now();raf=requestAnimationFrame(animate)}
  render();
 };
 if(posing)editor();
 async function refreshSkin(){
  const n=++request;
  try{
   const url=r.skin?'data:image/png;base64,'+r.skin:await api('role_skin',{color:r.color,hair:r.hair});
   if(n!==request||!canvas.isConnected)return;
   if($('#skinExport'))$('#skinExport').href=url;
   scene=viewport(canvas,rig||heroMesh(url.split(',')[1]),ui);
   render();
  }catch(e){error(e)}
 }
 if($('#skinFile')){
  $('#uploadSkin').onclick=()=>$('#skinFile').click();
  if($('#resetSkin'))$('#resetSkin').onclick=()=>{delete r.skin;mark();draw()};
  $('#skinFile').onchange=async e=>{
   const f=e.target.files[0];if(!f)return;
   try{
    if(f.size>100000)throw Error('请使用 100 KB 以内的 64 × 64 皮肤');
    const data=await new Promise((ok,fail)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=fail;reader.readAsDataURL(f)});
    await api('role_import',{role:{...r,id:r.id||'preview',skin:data}});
    if(draft===r){r.skin=data;mark();draw()}
   }catch(err){error(err)}finally{e.target.value=''}
  };
  $('#roleExport').onclick=async()=>{try{saveObject(await api('role_import',{role:r}),r.id+'.character.json')}catch(e){error(e)}};
  $('#roleImport').onclick=()=>$('#roleFile').click();
  $('#roleFile').onchange=async e=>{
   const f=e.target.files[0];if(!f)return;
   try{
    if(f.size>8*1024*1024)throw Error('角色文件过大');
    const next=await api('role_import',{role:JSON.parse((await f.text()).replace(/^\uFEFF/,''))});
    if(draft!==r||!confirm('将当前角色草稿替换为导入内容？已保存角色的 ID 会保留。'))return;
    if(index>=0)next.id=r.id;draft=next;resetHero();mark();draw();
   }catch(err){error(err)}finally{e.target.value=''}
  };
 }
 bindHero($('#heroWork'),r,null,(k)=>{
  if(k==='name')$('#hero h1').textContent=r.name;
  if(k==='id'){$('.sub code').textContent=mid+':'+(r.id||'new');$('#skinExport').download=(r.id||'player')+'.png'}
  if(['color','hair'].includes(k)&&!r.skin){clearTimeout(timer20);timer20=setTimeout(refreshSkin,100)}
  relayCost(r);hud20(r);
 });
 const observer=new ResizeObserver(()=>{if(canvas.isConnected){hud20(r);render()}});observer.observe(canvas);
 unmountRig=()=>{pause();clearTimeout(timer20);observer.disconnect();unmountRig=null};
 render();relayCost(r);hud20(r);refreshSkin();
}
function talentPanel(root){
 const list=draft.tree;
 hero.node=Math.min(hero.node,Math.max(0,list.length-1));
 const n=list[hero.node];
 const chart=()=>{
  const nodes=[],edges=[];let leaves=0,depth=0;
  function place(node,level){
   depth=Math.max(level,depth);
   const children=list.filter(x=>x.parent===node.id).map(x=>place(x,level+1));
   const x=children.length?(children[0].x+children.at(-1).x)/2:leaves++*164+82;
   const p={x,y:52+level*111,node};
   nodes.push(p);
   for(const child of children){
    const mid=p.y+54;
    edges.push(`<path d="M${x} ${p.y+24} V${mid} H${child.x} V${child.y-24}"/>`);
   }
   return p;
  }
  list.filter(n=>!n.parent).forEach(x=>place(x,0));
  const w=Math.max(164,leaves*164),h=depth*111+104;
  $('#talentMap').innerHTML=n?`<div class="treeCanvas" style="width:${w}px;height:${h}px"><svg width="${w}" height="${h}">${edges.join('')}</svg>${nodes.map(({node,x,y})=>`<button data-node20="${list.indexOf(node)}" class="${node===n?'active':''}" style="left:${x}px;top:${y}px"><b class="ell">${esc(node.name)}</b><small>${effects20[node.effect].replace(' %','')}${limit20[node.effect]>1?' +'+node.value:''}${['power','guard'].includes(node.effect)?'%':''}　·　${node.cost} SP</small></button>`).join('')}</div>`:'<p class="note">点击「新增节点」创建技能树。</p>';
  $$('[data-node20]').forEach(b=>b.onclick=()=>{hero.node=+b.dataset.node20;draw()});
 };
 const prior=Object.fromEntries([['','无前置 · 根节点'],...list.slice(0,hero.node).map(v=>[v.id,v.name])]);
 root.innerHTML=`<div class="heroCols"><div class="card"><div class="line cardtitle"><h2>${ic('plugin')}技能树</h2><span class="tag">${list.length} / 8</span><div class="grow"></div><button id="add20" ${list.length>=8?'disabled':''}>＋ 新增节点</button></div>
 <div id="talentMap"></div><p class="artnote">新增节点默认连接当前选中节点。选择无前置可创建独立分支。每个节点只能学习一次。</p></div>
 <div><div class="card"><div class="line cardtitle"><h2>${ic('grid')}成长规则</h2></div><div class="hfields">${heroNum('startPoints','初始技能点',draft.startPoints,0,99)}${heroNum('killsPerPoint','每点所需击杀',draft.killsPerPoint,1,100)}</div></div>
 ${n?`<div class="card"><div class="cardtitle line"><h2>${ic('sliders')}节点 ${hero.node+1}</h2><button class="plain danger" id="remove20">删除节点</button></div>
 <div class="hfields">${heroText('node.name','节点名称',n.name,18)}${heroText('node.id','节点 ID',n.id,48,true)}
 ${heroSelect('node.parent','前置技能',prior,n.parent)}${heroNum('node.cost','学习消耗 · SP',n.cost,1,20)}
 ${heroSelect('node.effect','技能效果',effects20,n.effect)}${limit20[n.effect]>1?heroNum('node.value','效果数值',n.value,1,limit20[n.effect]):''}</div>
 <p class="artnote">前置技能可选择列表中更早的节点。绑定解锁战技后，当前角色必须学会该节点，才能使用对应武器战技。其他角色各自判定。</p></div>`:''}</div></div>`;
 chart();
 $('#add20').onclick=()=>{
  let i=1;while(list.some(x=>x.id==='node_'+i))i++;
  hero.node=list.length;
  list.push({id:'node_'+i,name:'新技能 '+i,effect:'power',value:5,cost:1,parent:n?.id||''});mark();draw();
 };
 if(n)$('#remove20').onclick=()=>{
  if(!confirm('删除节点并将子节点连接到上一级？'))return;
  list.forEach(v=>{if(v.parent===n.id)v.parent=n.parent});list.splice(hero.node,1);mark();draw();
 };
 bindHero(root,draft,n,k=>{
  if(k==='node.effect'){n.value=Math.min(limit20[n.effect],Math.max(1,n.value||1));draw()}
  else chart();
 });
}
