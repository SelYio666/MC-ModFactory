'use strict';
const avatarClips={...clips20,entry:'切换技',link:'连携攻击'};
function avatarPanel(r){
 const m=r.model;
 return `<div class="card"><div class="line cardtitle"><h2>${ic('cube')}玩家模型</h2>
 <span class="tag">${m?m.bones.length+' 骨骼 · '+m.bones.reduce((s,b)=>s+b.boxes.length,0)+' 方块':'原版六部位'}</span></div>
 <div class="row hpad"><button id="loadAvatar" class="primary">导入模型 / 动画</button>
 <input id="avatarFile" type="file" accept=".json,.png,.bbmodel" multiple hidden>
 ${m?'<button id="exportAvatar">导出模型</button><button id="clearAvatar">恢复原版</button>':'<button id="demoAvatar">载入示例</button>'}</div>
 <p class="artnote">${m?'自定义模型用于第三人称。'+(m.bones.some(b=>b.id==='grip')?'主手跟随 grip 骨骼。':'没有 grip 骨骼，第三人称不绘制主手物品。')+'皮肤用于原版姿势。':'可导入 .bbmodel 与 PNG、.geo.json 与动画或 .model.json。'}</p></div>`;
}
function mountAvatar(r){
 $('#loadAvatar').onclick=()=>$('#avatarFile').click();
 $('#avatarFile').onchange=async e=>{
  try{await importModels([...e.target.files])}catch(err){error(err)}finally{e.target.value=''}
 };
 if(r.model){
  $('#exportAvatar').onclick=()=>saveObject(r.model,(r.id||'player')+'.model.json');
  $('#clearAvatar').onclick=()=>{
   if(!confirm('从草稿移除自定义模型和扩展动作？原版六部位动作会保留。'))return;
   delete r.model;resetHero();mark();draw();
  };
 }else $('#demoAvatar').onclick=async()=>{
  try{const m=await api('model_default',{group:'characters'});if(draft===r){r.model=m;resetHero();mark();draw()}}catch(err){error(err)}
 };
}
function relayPanel(r){
 const b=r.battle,mode=hero.move||'entry',s=b?.[mode];
 const fields=(list,prefix)=>list.map(([key,label,lo,hi])=>heroNum(prefix+'.'+key,label,prefix==='battle'?b[key]:s[key],lo,hi)).join('');
 return `<div class="card"><div class="line cardtitle"><h2>${ic('swap')}独立战斗</h2><button id="toggleBattle">${b?'改用武器数据':'启用独立战斗'}</button></div>
 ${b?`<div class="hfields">${fields([['capacity','能量上限',1,999],['start','初始能量',0,999],['regen','每秒回能',0,100],['gain','武器命中回能',0,100],['cooldownPct','武器冷却 · %',50,200]],'battle')}
 ${heroSelect('battle.trigger','开启连携的条件',{hit:'对敌造成伤害',kill:'击杀敌人',perfect:'完美闪避'},b.trigger)}
 ${heroNum('battle.window','连携窗口 · 刻',b.window,5,200)}</div>`:''}
 <p class="artnote">${b?'同一角色的武器共用能量与冷却。100% 为武器原始时长。满足条件后，在窗口内按 Y 触发下一名角色的连携攻击。':'沿用武器能量和冷却设置。启用后可制作切换技与连携攻击。'}</p></div>
 ${b?`<div class="card"><div class="line cardtitle">
 ${['entry','link'].map(k=>`<button data-move="${k}" class="${mode===k?'active':''}">${avatarClips[k]}</button>`).join('')}
 <div class="grow"></div><label class="switch21"><input type="checkbox" data-hero="move.enabled" ${s.enabled?'checked':''}>启用</label></div>
 <div class="hfields">${heroText('move.name','招式名称',s.name,18)}
 ${heroSelect('move.particle','环形粒子',{spark:'电火花',soul:'灵魂火',flame:'火焰',crit:'暴击'},s.particle)}
 ${fields([['power','基础伤害',1,100],['radius','半径 · 格',1,12],['cost','消耗能量',0,999],['cooldown','冷却 · 刻',5,2400],['delay','命中延迟 · 刻',0,40]],'move')}
 <label>结算时间<output id="delay21"></output></label></div>
 <p class="artnote">${mode==='link'?'前一名角色开启窗口时，连携替代切换技。':'正常入场时自动施放。'}只攻击可见的非同盟敌怪。能量不足或冷却中只换人。动画可在「全身动作」中调整。</p></div>`:''}`;
}
function relayClip(r,k){
 if(r.model?.clips[k])return k;
 return k==='entry'||(r.model&&!r.model.clips.ultimate)?'attack':'ultimate';
}
function mountRelay(r){
 $('#toggleBattle').onclick=()=>{
  if(r.battle){
   if(!confirm('移除当前角色的独立战斗配置？保存前可还原。'))return;
   delete r.battle;
  }else{
   const move=(name,cost,power,delay)=>({name,cost,power,delay,radius:5,cooldown:80,particle:'spark',enabled:true});
   r.battle={start:60,capacity:120,gain:12,regen:2,cooldownPct:100,window:50,trigger:'hit',entry:move('入场斩',5,8,4),link:move('连携斩',20,18,10)};
  }
  mark();draw();
 };
 for(const el of $$('[data-move]'))el.onclick=()=>{hero.move=el.dataset.move;hero.t=0;draw()};
}
function relayCost(r){
 if(!$('#delay21'))return;
 const b=r.battle,s=b[hero.move||'entry'];
 $('#delay21').textContent=s.cost>b.capacity?'超过能量上限':(s.delay/20).toFixed(2)+' 秒后命中';
}
