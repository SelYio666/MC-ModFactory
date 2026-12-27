'use strict';
let special='ultimate';
const specialTypes={
 dodge:['V','闪避','地面点按前冲，潜行时后撤。完美窗口从第 0 刻开始，必须短于或等于保护时间。单次闪避仅返还能量一次。'],
 charge:['C','蓄力攻击','按住蓄力，松开攻击。提前松开、换手或闪避会取消。满蓄后可保留 60 刻，超时取消。'],
 ultimate:['G','大招','点按立即施放，成功后获得所选增益。独立冷却不能短于共享冷却，切换物品不会刷新。']
};
const buffs={strength:'力量 Ⅰ',speed:'速度 Ⅰ',resistance:'抗性提升 Ⅰ',none:'无增益'};
function actionsView(tabs){
 const a=draft.arts;
 if(!a){artsView(tabs);return}
 const spec=a[special],isD=special==='dodge',isC=special==='charge';
 const [key,title,hint]=specialTypes[special];
 const controls=btn('undo',index<0?'取消':'还原','','','id="undo"')+btn('save',index<0?'创建资源':'保存更改','save','primary','id="save"');
 const buttons=Object.entries(specialTypes).map(([k,[hot,name]])=>`<button data-special="${k}" class="${special===k?'chosen':''}"><kbd>${hot}</kbd><b>${name}</b><small class="ell">${a[k]?esc(a[k].name):'未启用'}</small></button>`).join('');
 main.innerHTML=`<div class="studio"><div>${headline()}</div><div class="modeltabs">${tabs}<div class="row model-actions">${controls}</div></div>
 <div class="advnav">${buttons}</div><div id="arts" class="advanced"></div></div>`;
 mark(dirty);
 for(const el of $$('[data-special]'))el.onclick=()=>{special=el.dataset.special;draw()};
 const root=$('#arts');
 const energy=`<div class="card"><div class="cardtitle line"><h2>${ic('grid')}能量存档</h2><select id="persist" aria-label="能量持久化">${options({yes:'跨登录与重生保留',no:'仅当前生命'},a.persist===false?'no':'yes')}</select></div>
 <p class="artnote">同一玩家的同种武器共享能量。初始 ${a.start} / ${a.capacity}，命中 +${a.gain}，持有每秒 +${a.regen}。<button class="plain" data-act="arts">调整能量 →</button></p></div>`;
 const bindEnergy=()=>$('#persist').onchange=e=>{a.persist=e.target.value==='yes';mark()};
 if(!spec){
  root.innerHTML=`<div class="emptyRig card"><h2>${ic('fire')}${title}未启用</h2><p class="note">${hint}</p><button id="enableAction" class="primary">＋ 添加${title}</button></div><div>${energy}</div>`;
  bindEnergy();
  $('#enableAction').onclick=async()=>{
   const owner=draft,k=special;
   try{
    const preset=await api('arts_default');
    if(draft!==owner||view!=='actions'||k!==special)return;
    const action=preset[k];
    action.cost=Math.min(a.capacity,action.cost);
    if(k==='dodge')action.refund=Math.min(a.capacity,action.refund);
    a[k]=action;mark();draw();
   }catch(e){error(e)}
  };
  return;
 }
 const skill=spec.skill||{radius:1},fx=spec.fx;
 const targets={spec,skill,fx};
 const field=(label,k,min,max,step=1,group='spec')=>`<label>${label}<input type="number" min="${min}" max="${max}" step="${step}" data-special-field="${group}.${k}" value="${targets[group][k]??''}"></label>`;
 const menu=(label,k,values,group='spec')=>`<label>${label}<select data-special-field="${group}.${k}">${options(values,targets[group][k])}</select></label>`;
 const typeList=isC?{sweep:moves.sweep,pulse:moves.pulse}:{sweep:moves.sweep,pulse:moves.pulse,heal:moves.heal};
 const extra=isD?
  field('速度 · 格 / 刻','speed',.1,1.6,.05)+field('冷却 · 刻','cooldown',5,600)+field('保护 · 刻','frames',1,16)+field('完美窗口 · 刻','perfect',0,16)+field('完美回能','refund',0,a.capacity):
  isC?field('起蓄 · 刻','min',1,99)+field('满蓄 · 刻','full',2,100)+field('满蓄倍率','boost',1,5,.1):
  field('独立冷却 · 刻','recovery',1,12000)+menu('施放增益','buff',buffs)+(spec.buff==='none'?'':field('增益时间 · 刻','duration',1,1200));
 const hit=isD?'':`<div class="cardtitle line"><h2>${ic('sword')}施放效果</h2></div><div class="artfields">
 ${menu('技能类型','type',typeList,'skill')}${field(skill.type==='heal'?'治疗量':'基础伤害','power',.5,100,'any','skill')}${field('共享冷却 · 刻','cooldown',1,1200,1,'skill')}
 ${field('耐久消耗','cost',0,100,1,'skill')}${skill.type==='heal'?'':field('半径 · 格','radius',1,12,'any','skill')}${skill.type==='sweep'?field('扇形角度','angle',10,180,1,'skill'):''}</div>`;
 root.innerHTML=`<div class="artcol"><div class="card"><div class="line cardtitle"><h2>${ic('fire')}特效预览</h2><div class="grow"></div><span class="tag">示意画面</span><button id="pauseFx">暂停</button></div>
 <div class="arena"><canvas id="viewport" aria-label="进阶战技预览"></canvas><canvas id="vfx"></canvas><div class="legend"><b>${esc(spec.name)}</b><small>${key}　·　${title}</small></div></div>
 <div class="artfields">${menu('粒子','particle',particles,'fx')}${menu('轨迹','shape',shapes,'fx')}${field('粒子数','count',4,48,1,'fx')}</div></div>${energy}</div>
 <div class="artcol"><div class="card"><div class="cardtitle line"><h2>${ic('sliders')}${title}参数</h2><button class="plain danger" id="removeAction">移除${title}</button></div>
 <div class="artfields"><label class="longfield">招式名称<input maxlength="24" value="${esc(spec.name)}" data-special-field="spec.name"></label>${field('消耗能量','cost',0,a.capacity)}${extra}</div>
 ${hit}<div id="specialStats"></div>
 ${isC?'<label class="holdline">模拟按住时长<input type="range" id="holdTime" min="0" step="1"><output id="holdText"></output></label>':''}
 <p class="artnote">${hint} 20 刻约为 1 秒。可在游戏的按键设置中重新绑定。</p></div></div>`;
 bindEnergy();
 const hold=$('#holdTime');
 if(hold){hold.max=spec.full;hold.value=spec.full;hold.oninput=stats}
 function stats(){
  let values;
  if(isD)values=[['保护',spec.frames/20+' 秒'],['完美窗口',spec.perfect/20+' 秒'],['完美净回能',spec.perfect?spec.refund-spec.cost:'关闭']];
  else if(isC){
   hold.max=Math.max(1,spec.full||1);
   const t=+hold.value,r=Math.max(0,Math.min(1,(t-spec.min)/Math.max(1,spec.full-spec.min)));
   values=[['预计伤害',t<spec.min?'取消':+(skill.power*(1+(spec.boost-1)*r)).toFixed(2)],['满蓄伤害',+(skill.power*spec.boost).toFixed(2)],['满蓄时间',spec.full/20+' 秒']];
   $('#holdText').textContent=t+' 刻';
  }else values=[['独立冷却',spec.recovery/20+' 秒'],['增益时长',spec.buff==='none'?'无':spec.duration/20+' 秒'],['满能施放后',a.capacity-spec.cost+' ◆']];
  $('#specialStats').innerHTML=values.map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('');
 }
 stats();
 for(const el of root.querySelectorAll('[data-special-field]')){
  const [group,k]=el.dataset.specialField.split('.');
  el.oninput=()=>{
   const v=el.type==='number'?(el.value===''?null:+el.value):el.value;
   targets[group][k]=v;
   if(k==='name'){$('.legend b').textContent=v;$('.advnav .chosen small').textContent=v}
   if(k==='type'){
    if(v==='heal')delete skill.radius;else skill.radius??=4;
    if(v==='sweep')skill.angle??=100;else delete skill.angle;
   }
   stats();mark();
  };
  if(el.tagName==='SELECT')el.onchange=draw;
 }
 $('#removeAction').onclick=()=>{
  if(confirm('移除'+title+'及其特效设置？')){delete a[special];mark();draw()}
 };
 mountEffects(fx,skill);
}
