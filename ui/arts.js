'use strict';
const faceLabels={north:'北',south:'南',east:'东',west:'西',up:'上',down:'下'};
function sheetPanel(model,box){
 const layers=model.sheets;
 const shelf=layers?`<div class="swatches">${layers.map((l,i)=>`<a download="${esc(/\.png$/i.test(l.name)?l.name:l.name+'.png')}" href="data:image/png;base64,${esc(l.sheet)}" title="导出原图 · ${esc(l.name)}"><img src="data:image/png;base64,${esc(l.sheet)}" alt=""><span class="ell">${i+1} · ${esc(l.name)}</span></a>`).join('')}</div>`:'';
 const choose=(s,f)=>layers?`<select data-uv="${s}.5" aria-label="${s} 贴图" title="${esc(layers[f[5]].name)}">${layers.map((l,i)=>`<option value="${i}" ${i===f[5]?'selected':''}>${i+1} · ${esc(l.name)}</option>`).join('')}</select>`:'';
 return `<div class="sheet ${layers?'multi':''}">${shelf||`<div class="row"><img alt="原始贴图" src="data:image/png;base64,${esc(model.sheet)}"><div><b>原始 PNG</b><small>逐面 UV · 0–16</small></div><div class="grow"></div><a href="data:image/png;base64,${esc(model.sheet)}" download="${esc(draft.id)}.png">导出原图</a></div>`}
 <div class="uvhead"><span>面</span><span>U₀</span><span>V₀</span><span>U₁</span><span>V₁</span><span>旋转</span>${layers?'<span>贴图</span>':''}</div>
 ${Object.entries(box.faces).map(([s,f])=>`<div class="uvline"><small>${faceLabels[s]}</small>${f.slice(0,4).map((v,i)=>`<input aria-label="${s} ${i}" data-uv="${s}.${i}" value="${v}" type="number" min="0" max="16" step="any">`).join('')}<select aria-label="${s} 角度" data-uv="${s}.4">${options({0:'0°',90:'90°',180:'180°',270:'270°'},String(f[4]))}</select>${choose(s,f)}</div>`).join('')}</div>`;
}
let branchIndex=-1;
const triggers={sneak:'地面潜行',after:'地面命中后',aerial:'空中命中后',airborne:'腾空时',charged:'能量达到'};
const moves={sweep:'扇形横扫',pulse:'范围震荡',heal:'自身治疗',launch:'挑空',slam:'下坠打击'};
const shapes={arc:'扇形弧光',helix:'双圈螺旋',ring:'环形扩散'};
const particles={soul:'灵魂火',flame:'火焰',snow:'雪花',spark:'电火花',rod:'末地烛'};
const hues={soul:'#45eadf',flame:'#ff883e',snow:'#85bdff',spark:'#ecdf6f',rod:'#f5d7ff'};
async function toggleAir(){
 const owner=draft,a=owner.arts;
 if(a.air){
  if(!confirm('移除空中连招和引用空连段数的分支？'))return;
  delete a.air;a.branches=a.branches.filter(b=>b.trigger!=='aerial');branchIndex=-1;airTrack=false;
 }else{
  const preset=await api('arts_default');
  if(owner!==draft)return;
  a.air=preset.air;
 }
 mark();draw();
}
function condition(b){
 if(!b.trigger)return '未命中分支时';
 if(b.trigger==='charged')return '能量 ≥ '+b.value;
 if(['aerial','after'].includes(b.trigger))return (b.trigger==='after'?'地面':'空中')+'第 '+b.value+' 段后';
 return triggers[b.trigger];
}
function artsView(tabs){
 const a=draft.arts;
 const actions=`<div class="row model-actions">${a?'<button class="plain danger" id="offArts">停用战技</button>':''}${btn('undo',index<0?'取消':'还原','','','id="undo"')}${btn('save',index<0?'创建资源':'保存更改','save','primary','id="save"')}</div>`;
 main.innerHTML=`<div class="studio">${headline()}<div class="modeltabs">${tabs}${actions}</div><div id="arts"></div></div>`;
 mark(dirty);
 const root=$('#arts');
 if(!a){
  root.innerHTML=`<div class="card emptyRig"><h2>${ic('fire')}创建武器战技</h2><p class="note">为主手武器配置能量、粒子特效、空中连招和右键分支。保留现有技能与地面连招，缺少时自动补入示例。</p><button class="primary" id="onArts">＋ 启用战技</button></div>`;
  $('#onArts').onclick=async()=>{
   const owner=draft;
   try{
    const [preset,ground]=await Promise.all([api('arts_default'),api('combo')]);
    if(owner!==draft||!['arts','actions'].includes(view))return;
    draft.skill??={type:'sweep',power:8,cooldown:35,cost:1,radius:4,angle:100};
    draft.combo??=ground;draft.arts=preset;branchIndex=-1;mark();draw();
   }catch(e){error(e)}
  };
  return;
 }
 $('#offArts').onclick=()=>{
  if(confirm('停用能量、特效、分支、空连和进阶战技？地面连招及基础技能保留。')){
   delete draft.arts;airTrack=false;mark();draw();
  }
 };
 const rules=a.branches;
 if(!rules[branchIndex])branchIndex=-1;
 const i=branchIndex,b=rules[i]||a,skill=i<0?draft.skill:b.skill,fx=b.fx;
 const targets={a,b,skill,fx};
 const num=(title,path,max,min=0,step=1)=>{
  const [key,field]=path.split('.');
  return `<label>${title}<input data-art="${path}" type="number" min="${min}" max="${max}" step="${step}" value="${targets[key][field]??''}"></label>`;
 };
 const selectField=(title,path,items,value)=>`<label>${title}<select data-art="${path}">${options(items,value)}</select></label>`;
 const row=(r,n)=>`<button data-rule="${n}" class="${n===i?'current':''}"><span>${n<0?'·':'0'+(n+1)}</span><b class="ell">${esc(r.name||'基础技能')}</b><small>${condition(r)}</small><code>◆ ${r.cost}</code></button>`;
 const available={...triggers},types={...moves};
 if(!a.air)delete available.aerial;
 if(i<0){delete types.launch;delete types.slam}
 const max=b.trigger==='after'?draft.combo.steps.length:b.trigger==='aerial'?a.air?.steps.length:a.capacity;
 root.innerHTML=`<div class="artcol">
 <div class="card">
 <div class="line cardtitle"><h2>${ic('fire')}技能特效</h2><div class="grow"></div><span class="tag">示意预览</span><button id="pauseFx">Ⅱ　暂停</button></div>
 <div class="arena"><canvas id="viewport" aria-label="战技预览"></canvas><canvas id="vfx"></canvas><div class="legend"><b>${esc(b.name||moves[skill.type])}</b><small>${condition(b)} · 主手右键</small></div></div>
 <div class="artfields">${selectField('粒子类型','fx.particle',particles,fx.particle)}${selectField('轨迹','fx.shape',shapes,fx.shape)}${num('粒子数','fx.count',48,4)}</div>
 </div>
 <div class="card">
 <div class="line cardtitle"><h2>${ic('grid')}武器能量</h2><code id="energy"></code></div><div class="gauge"><div></div></div>
 <div class="artfields four">${num('能量上限','a.capacity',999,1)}${num('初始能量','a.start',999)}${num('命中回复','a.gain',999)}${num('每秒回复','a.regen',999)}</div></div>
 <div class="card line airlink"><div><h2>${ic('sword')}空中连招</h2><small>${a.air?a.air.steps.length+' 段 · 窗口 '+a.air.window+' 刻 · 落地重置':'腾空后沿用地面动作'}</small></div><div class="grow"></div><button id="toggleAir" class="plain">${a.air?'移除':'＋ 启用'}</button>${a.air?'<button id="editAir">编辑动作 →</button>':''}</div>
 </div>
 <div class="artcol">
 <div class="card"><div class="line cardtitle"><h2>${ic('plugin')}右键分支</h2><div class="grow"></div><small>从上到下匹配</small><button id="addRule" ${rules.length>=6?'disabled':''}>＋ 新增</button></div>
 <div class="rulelist">${rules.map(row).join('')}${row(a,-1)}</div></div>
 <div class="card">
 <div class="line cardtitle"><h2>${ic('sliders')}${i<0?'基础技能':'分支 '+(i+1)}</h2><div class="grow"></div>${i<0?'':`<button id="upRule" ${i?'':'disabled'}>上移</button><button id="downRule" ${i===rules.length-1?'disabled':''}>下移</button><button class="plain danger" title="删除分支" id="delRule">${ic('trash')}</button>`}</div>
 ${i<0?'':`<div class="artfields splitrule"><label>分支名称<input maxlength="24" data-art="b.name" value="${esc(b.name)}"></label>${selectField('触发条件','b.trigger',available,b.trigger)}${['airborne','sneak'].includes(b.trigger)?'':num(b.trigger==='charged'?'阈值':'命中段数','b.value',max,1)}</div>`}
 <div class="artfields">${selectField('技能类型','skill.type',types,skill.type)}${num('能量消耗','b.cost',999)}${num('冷却 · 刻','skill.cooldown',1200,1)}
 ${num(skill.type==='heal'?'治疗量':'伤害','skill.power',100,.5,'any')}${num('耐久消耗','skill.cost',100)}
 ${skill.type==='heal'?'':num('半径 · 格','skill.radius',12,1,'any')}${skill.type==='sweep'?num('夹角 · 度','skill.angle',180,10):''}</div>
 <p class="artnote">左键命中回能，主手持有时每秒回复。右键触发首个符合条件的分支，能量不足时取消施放。冷却和连招窗口均以刻计，20 刻为 1 秒。</p></div></div>`;
 const change=()=>{mark();draw()};
 const energy=()=>{
  $('#energy').textContent=`初始 ${a.start} / ${a.capacity}　·　${a.start>=b.cost?'施放后 '+(a.start-b.cost):'还差 '+(b.cost-a.start)}`;
  $('.gauge div').style.width=Math.min(100,a.start*100/Math.max(1,a.capacity))+'%';
 };
 energy();
 for(const el of root.querySelectorAll('[data-art]')){
  const [key,k]=el.dataset.art.split('.');
  el.oninput=()=>{
   const value=el.type==='number'?el.value===''?null:+el.value:el.value;
   targets[key][k]=value;
   if(k==='trigger')b.value=['sneak','airborne'].includes(value)?0:value==='charged'?a.capacity:1;
   if(k==='type'){
    if(value==='heal')delete skill.radius;else skill.radius??=4;
    if(value==='sweep')skill.angle??=100;else delete skill.angle;
   }
   if(k==='name'){$('.legend b').textContent=value;$('.rulelist .current b').textContent=value}
   if(key==='b'&&k==='cost')$('.rulelist .current code').textContent='◆ '+(value??'');
   if(key==='b'&&k==='value'){
    $('.rulelist .current small').textContent=condition(b);
    $('.legend small').textContent=condition(b)+' · 主手右键';
   }
   mark();energy();
  };
  if(el.tagName==='SELECT')el.onchange=draw;
 }
 root.querySelectorAll('[data-rule]').forEach(el=>el.onclick=()=>{branchIndex=+el.dataset.rule;draw()});
 $('#toggleAir').onclick=()=>toggleAir().catch(error);
 if(a.air)$('#editAir').onclick=()=>{airTrack=true;view='combo';draw();main.scrollTop=0};
 $('#addRule').onclick=()=>{
  const rule={name:'新分支',trigger:'charged',value:1,cost:Math.min(a.cost,a.capacity),skill:clone(draft.skill),fx:clone(a.fx)};
  const choices=[['sneak',0],...draft.combo.steps.map((_,n)=>['after',n+1]),...(a.air?.steps||[]).map((_,n)=>['aerial',n+1]),['airborne',0],['charged',a.capacity]];
  const free=choices.find(([t,v])=>!rules.some(r=>r.trigger===t&&r.value===v));
  if(!free)return toast('可用条件已占满，请修改现有分支',true);
  [rule.trigger,rule.value]=free;
  branchIndex=rule.trigger==='charged'?0:rules.length;
  if(rule.trigger==='aerial'&&rules.some(r=>r.trigger==='airborne'))branchIndex=rules.findIndex(r=>r.trigger==='airborne');
  rules.splice(branchIndex,0,rule);change();
 };
 if(i>=0){
  const shift=delta=>{rules.splice(i,1);branchIndex+=delta;rules.splice(branchIndex,0,b);change()};
  $('#upRule').onclick=()=>shift(-1);$('#downRule').onclick=()=>shift(1);
  $('#delRule').onclick=()=>{if(confirm('删除这条分支？')){rules.splice(i,1);branchIndex=-1;change()}};
 }
 mountEffects(fx,skill);
}
function mountEffects(fx,skill){
 const canvas=$('#viewport'),overlay=$('#vfx'),g=overlay.getContext('2d');
 const model=playerRig(),ui={state:'swing',t:0,yaw:-.62,pitch:.22,zoom:1.05,pick(){}};
 model.clips.swing.tracks.arm=[[0,-73,22,-52]];
 const scene=viewport(canvas,model,ui);
 const observer=new ResizeObserver(()=>scene.render());observer.observe(canvas);
 let raf,paused=matchMedia('(prefers-reduced-motion: reduce)').matches,last=0,t=.63;
 const pause=$('#pauseFx');
 const label=()=>pause.textContent=paused?'▶　播放':'Ⅱ　暂停';
 pause.onclick=()=>{paused=!paused;label()};label();
 function paint(now){
  raf=requestAnimationFrame(paint);
  if(now-last<32)return;
  if(!paused)t=(t+Math.min(80,now-last)/2200)%1;
  last=now;
  const w=overlay.clientWidth,h=overlay.clientHeight;
  if(overlay.width!==w||overlay.height!==h){overlay.width=w;overlay.height=h}
  g.clearRect(0,0,w,h);
  const count=Math.max(4,Math.min(48,fx.count)),r=Math.min(w*.41,h*.73)*(.68+.32*Math.min(1,(skill.radius||3)/5));
  const color=hues[fx.particle];
  g.shadowColor=color;g.shadowBlur=9;
  for(let i=0;i<count;i++){
   const u=i/(count-1);
   let angle=2*Math.PI*i/count,spread=r,y=h*.61;
   if(fx.shape==='arc'){angle=Math.PI/2+rad(skill.angle||120)*(u-.5);y=h*.49}
   if(fx.shape==='helix'){angle=4*Math.PI*u;spread*=.62;y=h*(.81-.6*u)}
   const phase=(t+1-u*.25)%1;
   spread*=.77+.23*phase;
   const x=w/2+Math.cos(angle)*spread;
   y+=Math.sin(angle)*spread*.29-9*phase;
   g.globalAlpha=.54+.45*Math.sin(Math.PI*phase);
   const size=3+(i*7%5);
   g.fillStyle=color;g.fillRect(x-size/2,y-size/2,size,size);
   g.fillStyle='#fff';g.fillRect(x-1,y-1,2,2);
   g.fillStyle=color;g.globalAlpha*=.5;g.fillRect(x+4,y+6+4*phase,2,2);
  }
 }
 scene.render();raf=requestAnimationFrame(paint);
 unmountRig=()=>{cancelAnimationFrame(raf);observer.disconnect();unmountRig=null};
}
