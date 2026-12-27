'use strict';
const extraKinds=['weapons','armor','mobs'];
const groups=['items','blocks',...extraKinds];
const materialNames={iron:'铁',gold:'金',diamond:'钻石',netherite:'下界合金'};
const weaponNames={sword:'单手剑',greatsword:'大剑',spear:'长枪',axe:'战斧',scythe:'镰刀'};
const armorNames={helmet:'头盔',chestplate:'胸甲',leggings:'护腿',boots:'战靴'};
const mobNames={zombie:'人形守卫 · 僵尸',spider:'爬行猎手 · 蜘蛛',cow:'温和牧牛 · 牛'};
function enabled(){return P.plugins||info.plugins.defaults}
function activePacks(){return info.plugins.list.filter(p=>enabled().includes(p.id))}
function firstGroup(){return [...extraKinds,'items','blocks'].find(g=>P[g].length)}
function extraFields(x){
 const materialField=combo('基础材质','material',materialNames,x.material);
 const dur=number('耐久度','durability',x.durability,1,100000);
 if(kind==='weapons')return section('sword','战斗属性',
  materialField+dur+number('攻击伤害','damage',x.damage,1,100,'any')+number('攻击速度 · 次 / 秒','speed',x.speed,0.1,8,'any')+
  number('攻击距离 · 格','reach',x.reach,1,8,'any')+
  `<div class="field">理论每秒伤害<div class="readout" id="dps"></div></div>`);
 if(kind==='armor')return section('armor','护甲属性',materialField+dur+
  number('护甲值','defense',x.defense,0,30)+number('盔甲韧性','toughness',x.toughness,0,20,'any')+
  number('击退抗性 · 0–1','resistance',x.resistance,0,1,'any')+`<p class="note">穿戴外观和修复材料由基础材质决定。下方颜色用于物品图标。</p>`);
 if(kind==='mobs')return section('mob','生物属性',
  number('最大生命值','health',x.health,1,1024,'any')+number('移动速度','speed',x.speed,0.01,1,'any')+
  (x.species==='cow'?'<label>攻击伤害<input disabled value="温和 · 不主动攻击"></label>':number('攻击伤害','damage',x.damage,0,100,'any'))+
  number('护甲值','defense',x.defense,0,30,'any')+
  `<label class="wide">掉落物 ID · 可选<input data-k="drop" list="materials" placeholder="例如 minecraft:leather" value="${esc(x.drop||'')}"></label>${materials(true)}<p class="wide note">沿用原型的模型和行为。物品栏使用同 ID 刷怪蛋，默认颜色用于生成原型皮肤和蛋图标。自定义 PNG 只替换图标。</p>`);
 return '';
}
function kindSelect(){
 if(kind==='weapons')return combo('武器类型','shape',weaponNames,draft.shape);
 if(kind==='armor')return combo('装备部位','slot',armorNames,draft.slot);
 return combo('生物原型','species',mobNames,draft.species);
}
function statInfo(){
 if(!extraKinds.includes(kind))return '';
 return `<div class="card stats"><div class="cardtitle row">${ic(symbols[kind])}<h2>${kind==='weapons'?'主手属性':kind==='armor'?'穿戴属性':'生成方式'}</h2></div><div id="statrows"></div></div>`;
}
function refreshStats(){
 const x=draft, rows=$('#statrows');if(!rows)return;
 if($('#dps'))$('#dps').textContent=(Number(x.damage||0)*Number(x.speed||0)).toFixed(1);
 const items=kind==='weapons'?[['攻击伤害',x.damage,100],['攻击速度',x.speed,8],['攻击距离',x.reach,8]]:
 kind==='armor'?[['护甲值',x.defense,30],['盔甲韧性',x.toughness,20],['击退抗性',x.resistance,1]]:[];
 rows.innerHTML=kind==='mobs'?`<p class="note">使用刷怪蛋或以下指令生成</p><code>/summon ${esc(mid)}:${esc(x.id||'new')} ~ ~ ~</code>`:
 items.map(([label,v,max])=>`<div class="stat"><small>${label}</small><div><i style="width:${Math.min(100,Math.max(0,v/max*100))}%"></i></div><b>${esc(v??'—')}</b></div>`).join('');
}
function pluginPanel(){
 ensureSaved();
 const records=info.plugins.list.map(p=>{
  const on=enabled().includes(p.id);
  return `<div class="plug"><div class="line"><h2>${ic('plugin')}${esc(p.name)} <small>v${esc(p.version)}</small></h2>${btn('togglePlugin',on?'已启用':'启用',on?'tick':'plus',on?'enabled':'',`data-value="${esc(p.id)}"`)}</div>
  <p>${esc(p.id)} · ${esc(p.description||'数据插件')}</p><div class="presets">${p.presets.map(({group,entry},i)=>btn('preset',esc(entry.name),symbols[group],'',`data-value="${esc(p.id)}" data-i="${i}" ${on?'':'disabled'}`)).join('')}</div></div>`;
 }).join('');
 const missing=enabled().filter(id=>!info.plugins.list.some(p=>p.id===id));
 dialog('插件管理',`<p>当前项目 · ${esc(P.name)}　点击已启用的预设创建资源。停用插件会保留已创建的资源。</p>
 <div class="pluginlist">${records||'<p>未发现插件，请导入 JSON 清单。</p>'}</div>
 ${[...info.plugins.errors,...missing.map(id=>'缺少插件 '+id)].map(s=>`<p class="danger">${esc(s)}</p>`).join('')}
 <div class="actions row">${btn('newPlugin','导入插件 JSON','upload')}<input style="display:none" id="pluginFile" type="file" accept=".json"><div class="grow"></div>${btn('reloadPlugins','重新扫描','history')}${btn('close','完成','','primary')}</div>`,true);
 $('#pluginFile').onchange=async e=>{
  try{
   const f=e.target.files[0];if(!f)return;
   if(f.size>262144)throw Error('插件不能超过 256 KB');
   const id=await api('install',{text:await f.text()});await overview();pluginPanel();
   $('#modal .err').innerHTML=`<span class="good">已安装 ${esc(id)}，点击启用后即可使用。</span>`;
  }catch(e){error(e)}
 };
}
async function togglePlugin(id){
 const ids=enabled();
 const plugins=ids.includes(id)?ids.filter(x=>x!==id):[...ids,id];
 apply(await api('save',{project:{...P,plugins}}));pluginPanel();
}
function choosePreset(g){
 const list=activePacks().map(p=>{
  const items=p.presets.map((r,i)=>r.group!==g?'':btn('preset',`${ic(symbols[g])}<span>${esc(r.entry.name)}</span><span class="grow"></span><code>${esc(r.entry.id)}</code>`,'','listbtn',`data-i="${i}" data-value="${esc(p.id)}"`)).join('');
  return items?`<div class="plug"><h3>${esc(p.name)}</h3>${items}</div>`:'';
 }).join('');
 dialog('新建'+kinds[g],`<p>选择一个预设作为起点，可在编辑器中修改全部属性。</p>${list||'<p>当前没有可用的预设，请先启用对应插件。</p>'}<div class="topgap">${btn('plugins','插件管理','plugin')}</div>`);
}
function fromPreset(id,i){
 const pack=activePacks().find(p=>p.id===id);
 const preset=pack?.presets[i];if(!preset)throw Error('该预设不可用，请重新扫描');
 if(!guard())return;
 const x=clone(preset.entry);
 for(let n=2;entry(x.id);n++)x.id=preset.entry.id.slice(0,40)+'_'+n;
 modal.close();select(preset.group,-1,x);
}
