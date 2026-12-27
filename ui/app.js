'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const main=$('#main'), modal=$('#modal'), pop=$('#pop'), side=$('aside');
const paths={
 spark:'m10 3 2.4 7.1L19 13l-6.6 2.3L10 22l-2.4-6.7L1 13l6.6-2.9L10 3ZM19 1v6m-3-3h6M20 17v4m-2-2h4',
 wand:'M4 20 2 18 15 5l3 3L5 21ZM12 8l3 3M6 2v5M3.5 4.5h5M19 12v6m-3-3h6M20 1v3m-1.5-1.5h3',
 tools:'M3 4h18v12H3zM8 20h8m-4-4v4M7 8l2 2-2 2m5 0h4',
 arrow:'M4 12h16m-6-6 6 6-6 6',
 flow:'M3 3h6v6H3zM15 15h6v6h-6zM15 3h6v6h-6zM9 6h6M12 6v12h3',
 hero:'M12 2 5 5v8l7 4 7-4V5zM5 5l7 4 7-4M12 9v8M4 22v-3l4-2m12 5v-3l-4-2',
 sword:'M4 20 16 8m-5 9-5-5M9 9l6-6 6-1-1 6-9 9-4-4zM3 18l3 3',
 armor:'M4 4l5-2c0 5 6 5 6 0l5 2 2 6-5 2v9H7v-9l-5-2z',
 mob:'M4 8 2 3l6 3h8l6-3-2 5v9l-4 4H8l-4-4ZM8 12h1m6 0h1M10 17h4',
 plugin:'M3 3h7v3a2 2 0 0 0 4 0V3h7v7h-3a2 2 0 0 0 0 4h3v7h-7v-3a2 2 0 0 0-4 0v3H3v-7h3a2 2 0 0 0 0-4H3Z',
 cube:'M12 2 3 7v10l9 5 9-5V7z M3 7l9 5 9-5M12 12v10',
 gem:'m3 9 5-6h8l5 6-9 12z M3 9h18M8 3l4 18 4-18',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 plus:'M5 12h14M12 5v14',minus:'M5 12h14',right:'m9 6 6 6-6 6',down:'m6 9 6 6 6-6',swap:'m8 9 4-4 4 4M8 15l4 4 4-4',
 search:'M18 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM16 15l5 6',
 check:'m8 12 3 3 5-6M12 2l8 3v7q0 6-8 10-8-4-8-10V5z',
 hammer:'m3 19 9-9 3 3-9 9H3z M8 7l4-4 4 1 6 6-5 5-6-7z',
 power:'M12 2v9M6 5a9 9 0 1 0 12 0',
 history:'M3 4v6h6M3.5 9a9 9 0 1 1 1 8M12 7v6l3 2',
 settings:'M4 8 7 4l3 1 1-3h3l1 3 3-1 3 4-2 3 2 3-2 5-4-1-1 4h-4l-1-4-4 1-2-5 2-3zM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
 file:'M5 3h10l4 4v14H5zM14 3v5h5M9 12h6M9 16h6',
 copy:'M9 9h11v12H9zM5 15H3V3h12v2',
 save:'M4 3h13l4 4v14H3V3zM8 3v6h8V3M7 21v-8h10v8',
 eye:'M2 12Q12 -3 22 12 12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 code:'m7 7-5 5 5 5M17 7l5 5-5 5M14 4l-4 16',
 sliders:'M3 7h5m4 0h9M3 17h10m4 0h4M8 5h4v4H8zM13 15h4v4h-4z',
 paint:'M21 10c0 5-4 3-7 5-2 2 3 6-3 6a9 9 0 1 1 10-11ZM7 10h.1M11 7h.1M16 9h.1M7 15h.1',
 upload:'M4 15v5h16v-5M12 16V3m-5 5 5-5 5 5',
 menu:'M3 5h18M3 12h18M3 19h18',x:'M6 6l12 12M6 18 18 6',
 link:'m10 14 4-4m-1 6-3 3a4 4 0 0 1-6-6l3-3m10 4 3-3a4 4 0 0 0-6-6l-3 3',
 trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15m-9 5v6m4-6v6',
 folder:'M3 5h7l2 3h9v12H3z',tick:'m4 12 5 5L20 6',
 fire:'M12 2C13 9 4 10 5 16a7 7 0 0 0 14-1c0-4-3-6-3-6l-1 3Q17 6 12 2Z',
 play:'M5 3v18l15-9z',more:'M5 12h.1M12 12h.1M19 12h.1',
 food:'M5 3v6q0 4 6 1V3M8 3v18M19 3q-6 2-4 11h4M19 3v18',
 back:'M9 5l-6 6 6 6M3 11h11q6 0 6 8'
};
const ic=k=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${k==='more'?3.7:1.7}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]||paths.file}"/></svg>`;
$$('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',ic(el.dataset.icon)));
const esc=v=>String(v??'').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]));
const clone=v=>structuredClone(v), str=v=>JSON.stringify(v,null,2);
const btn=(act,text,icon='',cls='',attrs='')=>`<button type="button" data-act="${act}" class="${cls}" ${attrs}>${icon?ic(icon):''}${text}</button>`;
const bare=(act,icon,label)=>btn(act,'',icon,'plain',`title="${label}" aria-label="${label}"`);
const sprite=(src,alt='')=>src?`<img src="${esc(src)}" alt="${esc(alt)}">`:ic('cube');
const kinds={wizard:'新手制作向导',mesh:'模型与动作转换',production:'多 AI 生产中心',home:'项目首页',characters:'角色',weapons:'武器',armor:'护甲',mobs:'生物',items:'物品',blocks:'方块',recipes:'配方',settings:'项目设置',history:'构建记录'};
const types={shaped:'有序合成',shapeless:'无序合成',smelting:'熔炉',blasting:'高炉',smoking:'烟熏炉',campfire_cooking:'营火'};
const modes={build:'构建 JAR',generate:'生成源码',test:'构建并测试'};
const symbols={characters:'hero',weapons:'sword',armor:'armor',mobs:'mob',items:'gem',blocks:'cube',recipes:'grid',food:'food',settings:'settings',history:'history'};
const palette=['#FFB53C','#F17758','#EB84B5','#AA91F2','#699EFA','#50CFDE','#56DDB2','#A1D666'];
let state,info,P,mid,kind,index,draft,view='edit',dirty=false,textureEdit,task={},zoom=10,closed=new Set(),previewSeq=0,timer,working=false,jobTimer;
async function api(action,data={}){
 const res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Factory':$('meta[name=factory]').content},body:JSON.stringify({action,mid,rev:state?.rev,...data})});
 const result=await res.json();
 if(!res.ok) throw Error(result.error||'连接已过期，请刷新页面');
 return result.value;
}
function toast(msg,bad=false){
 const t=$('#toast'); t.textContent=msg;t.className=bad?'bad':'';
 clearTimeout(timer);timer=setTimeout(()=>t.textContent='',bad?6000:3100);
}
function error(e){
 const message=e.message||String(e);
 if(modal.open && $('#modal .err'))$('#modal .err').textContent=message;
 else toast(message,true);
}
function dialog(title,html,big=false){
 modal.className=big?'big':'';
 modal.innerHTML=`<div class="line"><h2>${title}</h2>${bare('close','x','关闭')}</div>${html}<div class="err"></div>`;
 if(!modal.open)modal.showModal();
}
function popup(el,html){
 pop.innerHTML=html;pop.hidden=false;
 const b=el.getBoundingClientRect();
 pop.style.left=Math.max(8,Math.min(innerWidth-pop.offsetWidth-12,b.left))+'px';
 pop.style.top=Math.max(6,Math.min(innerHeight-pop.offsetHeight-8,b.bottom+5))+'px';
}
async function overview(){
 info=await api('overview');
 $('#env').innerHTML=`<i class="dot ${info.doctor.ok?'':'off'}"></i>${info.doctor.ok?'环境就绪 · JDK 21':'配置构建环境'}`;
}
function local(k){return (k||'').replace(new RegExp('^'+mid+':'),'')}
const entries=()=>groups.flatMap(g=>P[g]),entry=k=>entries().find(a=>a.id===local(k));
const named=k=>entry(k)?.name||k;
const iconOf=k=>state.icons[local(k)];
const recipeIcon=r=>r.type==='shaped'||r.type==='shapeless'?'grid':'fire';
function recipeName(r){return `${named(r.result)} · ${types[r.type]}`}
const rels=id=>P.recipes.map((r,i)=>[r,i]).filter(([r])=>[r.result,r.ingredient,...r.ingredients||[],...Object.values(r.key||{})].some(k=>local(k)===id));
const guard=()=>!dirty||confirm('当前编辑尚未保存，放弃更改吗？');
function mark(v=true){
 dirty=v;
 const s=$('#save'), undo=$('#undo');
 if(s)s.disabled=!v;
 if(undo)undo.disabled=!v;
 if($('#saved'))$('#saved').innerHTML=v?btn('save','保存','save','quick primary'):`${ic('tick')} 已保存`;
}
function tree(){
 $('#switch').innerHTML=`<span class="projectIcon">${sprite(iconOf(P.blocks[0]?.id||entries()[0]?.id))}</span><div class="grow ell"><b>${esc(P.name)}</b><small>${esc(P.id)} · ${esc(P.version)}</small></div>${ic('swap')}`;
 const query=$('#search').value.trim().toLowerCase();
 let html='';
 for(const g of ['characters',...groups,'recipes']){
  const rows=P[g].map((x,i)=>[x,i]).filter(([x])=>[x.id,x.name,x.en,g==='recipes'?recipeName(x):''].join(' ').toLowerCase().includes(query));
  if(query&&!rows.length)continue;
  const open=query||!closed.has(g);
  html+=btn('toggle',`${ic(symbols[g])}${kinds[g]}<span class="count">${rows.length}</span>`,open?'down':'right','folder',`data-group="${g}"`);
  if(open)html+=rows.map(([x,i])=>btn('pick',`${g==='recipes'?ic(recipeIcon(x)):g==='characters'?ic('hero'):sprite(iconOf(x.id))}<span class="ell">${esc(g==='recipes'?recipeName(x):x.name)}</span>`, '',`leaf ${g===kind&&i===index?'selected':''}`,`data-group="${g}" data-i="${i}" title="${esc(x.id)}"`)).join('');
 }
 $('#tree').innerHTML=html||'<p class="empty">没有匹配的资源</p>';
 $$('.asidefoot button').forEach(b=>b.classList.toggle('selected',kind===b.dataset.act));
}
function apply(data){
 state=data;P=data.project;P.characters??=[];for(const g of groups)P[g]??=[];mid=P.id;window.history.replaceState(null,'','#'+mid);
 document.title=P.name+' · MC-ModFactory';
 if(data.warnings.length) toast(data.warnings[0],true);
}
async function load(id){
 const data=await api('load',{mid:id});
 apply(data);document.body.classList.remove('boot');$('#meshTab').disabled=false;$('#search').value='';closed=new Set(P.weapons.length?['items','blocks','recipes','armor','mobs']:[]);
 if(P.characters.length)closed.add('weapons');
 select('home');
}
function select(g,i=-1,newDraft=null,tab='edit'){
 if(g==='characters')resetHero();
 airTrack=false;branchIndex=-1;special='ultimate';kind=g;index=i;view=tab;zoom=10;textureEdit=undefined;dirty=false;
 if(g==='wizard'||g==='history'||g==='home'||g==='mesh'||g==='production')draft={};
 else if(g==='settings')draft={name:P.name,en:P.en||'',version:P.version,license:P.license||'All Rights Reserved'};
 else draft=clone(newDraft||P[g][i]);
 closed.delete(g);tree();side.classList.remove('show');main.scrollTop=0;
 draw();mark(!!newDraft);
}
function field(label,k,value,opts=''){
 return `<label>${label}<input data-k="${k}" value="${esc(value)}" ${opts}></label>`;
}
const number=(label,k,v,min,max,step=1)=>field(label,k,v,`type="number" step="${step}" min="${min}" max="${max}"`);
const options=(items,current)=>Object.entries(items).map(([k,v])=>`<option value="${esc(k)}" ${k===current?'selected':''}>${esc(v)}</option>`).join('');
const combo=(label,k,items,value)=>`<label>${label}<select data-k="${k}">${options(items,value)}</select></label>`;
function section(icon,title,fields){return `<section><h2>${ic(icon)}${title}</h2><div class="fields">${fields}</div></section>`}
const idInput=()=>field('资源 ID','id',draft.id,`class="mono" placeholder="例如 amber_gem" ${index>=0?'disabled':''}`);
function details(){
 let x=draft, block=kind==='blocks';
 const basic=field('显示名称','name',x.name,'placeholder="例如 琥珀晶石"')+field('英文名称','en',x.en,'placeholder="可选"')+idInput()+
  (extraKinds.includes(kind)?kindSelect():block?number('亮度等级','light',x.light??0,0,15):number('最大堆叠数量','stack',x.stack??64,1,99));
 let out=section('sliders','基本信息',basic)+extraFields(x)+(kind==='weapons'?skillFields():'');
 if(block) out+=section('cube','方块属性',number('硬度','hardness',x.hardness??1.5,0,10000,'any')+number('爆炸抗性','resistance',x.resistance??4,0,3600000,'any'));
 if(x.food)out+=section('food','食物属性',number('恢复饥饿值','food.nutrition',x.food.nutrition,1,20)+number('饱和度系数','food.saturation',x.food.saturation,0,10,'any'));
 const c=x.color||'#52B7A4';
 const custom=textureEdit===undefined?state.custom.includes(x.id):!!textureEdit;
 const styles=Object.entries({gem:'晶石',ingot:'金锭',candy:'糖果'}).map(([k,label])=>btn('style',`<img id="style-${k}" alt="">${label}`,'',(x.style||'gem')===k?'on':'',`data-value="${k}"`)).join('');
 const appearance=((custom&&kind!=='mobs')?'':(block||extraKinds.includes(kind)?'':`<div class="wide field">图标样式<div class="group">${styles}</div></div>`)+
 `<div class="wide field">贴图颜色<div class="shelf"><input type="color" id="color" aria-label="拾取颜色" value="${esc(c)}"><input class="hex" aria-label="颜色代码" maxlength="7" value="${esc(c)}">${palette.map(v=>btn('swatch','','','chip'+(c===v?' picked':''),`style="background:${v}" data-value="${v}" aria-label="颜色 ${v}"`)).join('')}</div></div>`)+
 `<div class="wide row">${btn('upload',custom?'替换自定义贴图':'导入 PNG 贴图','upload','upload')}${custom?btn('resetPNG','恢复默认'):''}<input type="file" id="png" accept="image/png" hidden style="display:none"></div>`;
 return out+section('paint','外观与贴图',appearance+(x.model?'<p class="note wide">已使用立体模型。此处编辑工作台图标或刷怪蛋，游戏内模型配色请在模型标签中调整。</p>':''));
}
function craft(){
 const r=draft, isGrid=r.type==='shaped'||r.type==='shapeless';
 let html=section('sliders','配方信息',idInput()+combo('配方类型','type',types,r.type)+combo('产物','result',Object.fromEntries(entries().map(x=>[x.id,`${x.name} · ${x.id}`])),local(r.result))+(isGrid?number('产物数量','count',r.count??1,1,99):''));
 if(!isGrid)return html+section('fire','烧炼设置',`<label class="wide">材料 ID<input data-k="ingredient" list="materials" value="${esc(r.ingredient)}"></label>`+number('耗时（游戏刻）','time',r.time??200,1,72000)+number('经验值','xp',r.xp??0,0,1000,'any'))+materials();
 return html+section('grid','合成台',`<div class="wide tiles">${slots().map((v,i)=>btn('slot',v?`${sprite(iconOf(v))}<small class="ell">${esc(named(v))}</small>`:ic('plus'),'','',`data-i="${i}" title="${esc(v||'添加材料')}"`)).join('')}</div><p class="wide note">点击格子选择或移除材料。${r.type==='shaped'?'摆放位置决定合成图案。':'无序配方只计算材料与数量。'}</p>`);
}
function materials(drops=false){
 const ids=info.catalog.length?info.catalog:['quartz','sugar','kelp','stick','stone','iron_ingot','amethyst_shard'];
 return `<datalist id="materials">${entries().filter(x=>!drops||!P.mobs.includes(x)).map(x=>`<option value="${esc(x.id)}">${esc(x.name)}</option>`).join('')}${ids.map(k=>`<option value="minecraft:${esc(k)}"></option>`).join('')}</datalist>`;
}
function slots(){
 let a=Array(9).fill('');
 if(draft.type==='shapeless')draft.ingredients.forEach((k,i)=>a[i]=k);
 else draft.pattern.forEach((row,y)=>[...row].forEach((v,x)=>a[y*3+x]=draft.key[v]||''));
 return a;
}
function setSlot(i,value){
 const a=slots();a[i]=value;
 if(draft.type==='shapeless')draft.ingredients=a.filter(Boolean);
 else{
  const used=[...new Set(a.filter(Boolean))];
  draft.key=Object.fromEntries(used.map((v,j)=>['ABCDEFGHI'[j],v]));
  draft.pattern=[0,3,6].map(n=>a.slice(n,n+3).map(v=>v?'ABCDEFGHI'[used.indexOf(v)]:' ').join(''));
 }
 mark();draw();
}


function preview(){
 const recipe=kind==='recipes',id=recipe?local(draft.result):draft.id, rows=recipe?[]:rels(id);
 let html=`<div class="card"><div class="line cardtitle"><h2>${ic('eye')}${recipe?'产物预览':'实时预览'}</h2><div class="row">${bare('smaller','minus','缩小')}<small id="zoom">${zoom}×</small>${bare('larger','plus','放大')}</div></div>
 <div class="stage"><img id="pimg" alt=""><small id="dims"></small></div>
 <div class="caption row"><div class="slot"><img id="mini" alt=""><i id="amt"></i></div><div class="ell"><strong id="pname"></strong><code class="ell" id="pkey"></code></div></div></div>`;
 if(recipe)return html+`<div class="card"><div class="cardtitle row"><h2>${ic('grid')}材料清单</h2></div><div class="relate">${[...new Set(draft.ingredients||Object.values(draft.key||{}))].concat(draft.ingredient?[draft.ingredient]:[]).map(v=>`<p class="empty">${esc(named(v))}</p>`).join('')}</div></div>`;
 return html+statInfo()+skillPanel()+`<div class="card"><div class="line cardtitle"><h2>${ic('link')}关联配方</h2><span class="count">${rows.length}</span></div><div class="relate">${rows.map(([r,i])=>btn('pick',`${sprite(iconOf(r.result))}<span class="ell">${esc(recipeName(r))}</span><span class="grow"></span><small>${local(r.result)===id?'产出':'材料'}</small>${ic('right')}`,'','plain',`data-group="recipes" data-i="${i}"`)).join('')||'<p class="empty">尚未关联配方</p>'}</div></div>`;
}
async function refreshPic(){
 refreshStats();refreshSkill();
 const seq=++previewSeq;
 if(!$('#pimg'))return;
 const recipe=kind==='recipes', x=recipe?entry(draft.result):draft;
 if(!x)return;
 $('#pname').textContent=x.name||'未命名';$('#pkey').textContent=mid+':'+(x.id||'new');
 $('#amt').textContent=recipe?draft.count??1:['weapons','armor'].includes(kind)?1:x.stack??64;
 $('#pimg').width=zoom*16;$('#zoom').textContent=zoom+'×';
 const c=x.color||'#52B7A4';
 if(!/^#[\da-f]{6}$/i.test(c))return;
 $('.stage').style.setProperty('--glow',c+'1c');
 const base={...x,id:/^[a-z][a-z0-9_]{0,47}$/.test(x.id)?x.id:'preview'};
 const block=recipe?P.blocks.some(b=>b.id===x.id):kind==='blocks';
 const get=style=>api('preview',{entry:style?{id:'preview',color:c,style}:base,block:style?false:block,default:!!style||(!recipe&&(textureEdit===null||index<0))});
 let src=recipe?iconOf(x.id):textureEdit;
 if(!src)src=await get();
 if(seq!==previewSeq)return;
 const img=$('#pimg');img.onload=()=>{if($('#dims'))$('#dims').textContent=`${img.naturalWidth} × ${img.naturalHeight} px`};
 img.src=src;$('#mini').src=src;
 if($('#style-gem'))await Promise.all(['gem','ingot','candy'].map(async k=>{
  const v=await get(k);if(seq===previewSeq&&$('#style-'+k))$('#style-'+k).src=v;
 }));
}
function headline(){
 const title=['settings','history'].includes(kind)?kinds[kind]:index<0?'新建'+kinds[kind]:kind==='recipes'?recipeName(draft):draft.name;
 const sub=['settings','history'].includes(kind)?mid:mid+':'+(draft.id||'new');
 const tag=['settings','history'].includes(kind)?'':`<span class="tag">${draft.food?'食物':kinds[kind]}</span>`;
 return `<div class="headline line"><div><div class="row"><h1>${esc(title)}</h1>${tag}</div><div class="sub"><code>${esc(sub)}</code>${bare('copy','copy','复制资源 ID')}</div></div>
 ${kind==='history'?bare('history','history','刷新构建记录'):`<div class="row"><small id="saved"></small>${index>=0?bare('more','more','资源操作'):''}</div>`}</div>`;
}
function draw(){
 unmountRig?.();
 $('#crumb').innerHTML=`<span class="ell">${esc(P.name)}</span>${ic('right')}<b>${kinds[kind]}</b>`;
 $('#home').setAttribute('aria-current',kind==='home'?'page':'false');
 $('#factory').setAttribute('aria-current',kind==='production'?'page':'false');
 $('#meshTab').setAttribute('aria-current',kind==='mesh'?'page':'false');
 $('#wizardTab').setAttribute('aria-current',kind==='wizard'?'page':'false');
 main.dataset.view=kind;
 if(kind==='wizard'){Promise.resolve(wizardView()).catch(error);return}
 if(kind==='mesh'){meshView();return}
 if(kind==='production'){productionView().catch(error);return}
 if(kind==='home'){homeView();return}
 if(kind==='history'){main.innerHTML='<p>正在读取构建记录…</p>';historyView().catch(error);return}
 if(kind==='characters'){heroView();return}
 const settings=kind==='settings';
 const tabs=studioTabs();
 if(view==='actions'){actionsView(tabs);return}
 if(view==='arts'){artsView(tabs);return}
 if(view==='model'){modelView(tabs);return}
 if(view==='combo'){comboView(tabs);return}
 const form=settings?section('settings','项目信息',field('模组名称','name',draft.name)+field('英文名称','en',draft.en)+field('版本号','version',draft.version)+field('许可声明','license',draft.license)+`<label class="wide">模组 ID<input disabled value="${esc(mid)}"></label>`):
 view==='json'?`<section><textarea spellcheck="false" id="raw" aria-label="JSON 源码">${esc(str(draft))}</textarea><p class="note topgap">仅编辑当前资源。保存时会检查整个项目的引用关系。</p></section>`:kind==='recipes'?craft():details();
 const right=settings?`<div class="card"><div class="cardtitle row"><h2>${ic('cube')}构建目标</h2></div><div style="padding:0 16px 18px"><p class="note">Minecraft Java 1.21.1<br>NeoForge 21.1.268<br>Gradle 9.2.1 · JDK 21</p><div class="spacer"></div>${btn('env','检查环境','settings')}</div></div>`:preview();
 main.innerHTML=`<div class="layout"><div class="content">${headline()}${settings?'':tabs}${form}<div class="actions row">${settings?btn('open','项目目录','folder','plain'):index>=0?btn('delete','删除','trash','plain danger'):''}<div class="grow"></div>${btn('undo',index<0?'取消':'还原','','','id="undo"')}${btn('save',index<0&&!settings?'创建资源':'保存更改','save','primary','id="save"')}</div></div><div class="right">${right}</div></div>`;
 mark(dirty);refreshPic().catch(error);
}
function parseRaw(){
 if(!$('#raw'))return;
 const x=JSON.parse($('#raw').value);
 if(!x||Array.isArray(x)||typeof x!=='object'||typeof x.id!=='string')throw Error('请输入单个资源对象');
 if(index>=0&&x.id!==P[kind][index].id)throw Error('已有资源 ID 不可修改，可以复制为新资源');
 if(kind==='recipes'){
  if(!Object.hasOwn(types,x.type)||typeof x.result!=='string'||(x.ingredient!==undefined&&typeof x.ingredient!=='string'))throw Error('请补全配方类型与产物');
  const a=x.type==='shaped'?x.pattern:x.ingredients;
  if(x.type==='shaped'&&(!x.key||typeof x.key!=='object'||Object.values(x.key).some(v=>typeof v!=='string')))throw Error('请填写配方 key');
  if(['shaped','shapeless'].includes(x.type)&&(!Array.isArray(a)||a.some(v=>typeof v!=='string')))throw Error('请核对配方列表');
 }
 draft=x;
}
function fresh(g,copy=false){
 if(!guard())return;
 const def={items:{id:'',name:'',style:'gem',color:'#FFB53C',stack:64},food:{id:'',name:'',style:'candy',color:'#56DDB2',stack:16,food:{nutrition:4,saturation:0.4}},blocks:{id:'',name:'',color:'#699EFA',light:0,hardness:1.5,resistance:4},recipes:{id:'',type:'shaped',result:entries()[0].id,pattern:['   ','   ','   '],key:{},count:1}};
 const x=copy?{...clone(P[kind][index]),id:''}:def[g];
 if(copy&&x.name)x.name+=' 副本';
 select(g==='food'?'items':g,-1,x);
 $('input[data-k=id]')?.focus();
}
async function save(remove=false){
 if(working)return;
 if(!remove)parseRaw();
 const p=clone(P),x=clone(draft),g=kind;
 if(x.en==='')delete x.en;if(x.drop==='')delete x.drop;
 if(g==='settings'){delete p.en;Object.assign(p,x)}
 else if(remove)p[g].splice(index,1);
 else if(index<0)p[g].push(x);
 else p[g][index]=x;
 let changes={};
 if(groups.includes(g)&&(textureEdit!==undefined||remove)){
  changes={textureId:remove?P[g][index].id:x.id,png:remove?null:textureEdit?.split(',')[1]||null};
 }
 if(!remove&&view!=='json'&&$('.hex')&&!/^#[0-9a-f]{6}$/i.test($('.hex').value))throw Error('请填写 6 位十六进制颜色');
 working=true;
 try{
  const data=await api('save',{project:p,...changes});
  apply(data);modal.close();
  if(g==='settings')await overview();
  if(remove)select(firstGroup(),0);
  else if(g==='characters'){if(index<0)index=P.characters.length-1;tree();mark(false);draw()}
  else if(view==='model'||view==='combo'||view==='arts'||view==='actions'){
   if(index<0)index=P[g].length-1;
   textureEdit=undefined;tree();mark(false);
   $('.headline').outerHTML=headline();$('#save').textContent='保存更改';$('#undo').textContent='还原';mark(false);
  }else select(g,index<0&&g!=='settings'?P[g].length-1:index);
  toast(remove?'已删除，原内容已备份':'已保存到本地项目');
 }finally{working=false}
}


function ensureSaved(){if(dirty)throw Error('请先保存更改或还原当前编辑')}
async function historyView(){
 const id=mid, rows=await api('history');
 if(kind!=='history'||id!==mid)return;
 main.innerHTML=`<div class="history">${headline()}<div id="ongoing"></div>${rows.map(r=>`<div class="record line"><div><strong>${esc(r.run)} · ${modes[r.mode]||'构建'} · ${esc(r.version)}</strong><p class="${r.state==='success'?'good':'danger'}">${r.state==='success'?esc(r.jar||'已生成工程源码')+(r.game_test==='passed'?' · GameTest 通过':''):'失败'}</p><small>${esc(r.date)}</small></div><div class="row">${r.state==='success'?btn('verify','核验','check','',`data-run="${esc(r.run)}"`):btn('aiLog','AI 诊断','','',`data-run="${esc(r.run)}"`)+btn('err','详情','','',`data-run="${esc(r.run)}"`)}${btn('open','目录','folder','',`data-run="${esc(r.run)}"`)}</div></div>`).join('')||'<div class="empty">暂无历史构建记录。请从右上角选择构建方式。</div>'}</div>`;
 updateLog();
}
function updateLog(){
 let t=task,run=t.state==='running';
 $('#status').innerHTML=t.state?`${ic(run?'history':t.state==='success'?'tick':'x')}${esc(t.mid)} · ${modes[t.mode]}${run?'进行中':t.state==='success'?'成功':'失败'}`:`${ic('history')} 构建记录`;
 const log=$('#ongoing');
 if(log&&t.mid===mid){
  log.innerHTML=`<div class="card" style="padding:16px"><h2>${esc(modes[t.mode])} · ${run?'正在执行…':t.state==='success'?'已完成':'失败'}</h2><pre>${esc(t.message||t.log||t.report?.jar||'正在准备项目文件…')}</pre></div>`;
  if(t.state==='failed'&&t.run){
   log.insertAdjacentHTML('beforeend',btn('aiLog','查看报错并诊断','','',`data-run="${esc(t.run)}"`)+
    (t.ai_job?btn('aiRead','取回自动诊断','','primary',`data-job="${esc(t.ai_job)}"`):'')+
    (t.ai_error?`<p>${esc(t.ai_error)}</p>`:''));
  }
  const pre=log.querySelector('pre');if(!t.message)pre.scrollTop=pre.scrollHeight;
 }
}
async function poll(){
 clearTimeout(jobTimer);
 const prev=task.state;
 task=await api('status');updateLog();
 if(task.state==='running'||task.ai_pending)jobTimer=setTimeout(()=>poll().catch(error),1200);
 else if(prev==='running'||task.state==='failed'){
  if(kind==='history')await historyView();
  else if(kind==='home' && task.mid===mid)homeView();
  await overview();toast(task.state==='success'?'构建完成，请在构建记录中打开目录':'构建失败，请查看详情',task.state!=='success');
 }
}
async function build(mode,online=false){
 ensureSaved();task=await api('build',{mode,online});modal.close();select('history');await poll();
}
function envDialog(){
 const d=info.doctor;
 dialog('环境配置',`<p>${esc(d.msg)}</p>
 <div class="envLine">${ic('tools')} Python <small>正在运行</small></div>
 <div class="envLine">${ic('code')} JDK 21 <small>${d.java?'已检测':'待安装'}</small><code>${esc(d.java||'请解压完整发行包，双击一键安装.cmd 自动配置')}</code></div>
 <div class="envLine">${ic('hammer')} Gradle 9.2.1 <small>${d.ok?'已检测':'待初始化'}</small><code>${esc(d.gradle||'随包提供 Gradle Wrapper')}</code></div>
 <div class="envLine">${ic('cube')} 原版物品索引 <small>${info.catalog.length?info.catalog.length+' 项':'待生成'}</small></div>
 <p>联网初始化会下载缺少的依赖，编译当前项目并运行 GameTest。仅编辑项目和生成源码时可跳过。</p>
 <div class="actions row">${btn('doctor','重新检测')}<div class="grow"></div>${btn('online','联网初始化并测试','play','primary',d.java?'':'disabled')}</div>`);
}
function chooseColor(c){
 mark(); $('.hex').value=c;
 if(!/^#[\da-f]{6}$/i.test(c))return;
 draft.color=c;$('#color').value=c;
 $$('.chip').forEach(el=>el.classList.toggle('picked',el.dataset.value===c.toUpperCase()));
 refreshPic().catch(error);
}
async function click(el){
 const {act,group,i,value,run}=el.dataset;
 if(act.startsWith('mesh_'))return meshAction(act);
 if(act.startsWith('auto_'))return autoAction(act,el);
 if(act.startsWith('prod_'))return productionAction(act,el);
 switch(act){
  case 'ai':ensureSaved();await openAIStudio(({weapons:'weapon',mobs:'mob',history:'diagnose'})[kind]||'character');break;
  case 'aiLog':ensureSaved();await openAIStudio('diagnose',await api('ai_log',{run}));break;
  case 'aiRead':ensureSaved();await openAIStudio('diagnose','',el.dataset.job);break;
  case 'side':side.classList.toggle('show');break;
  case 'hideSide':side.classList.remove('show');break;
  case 'commands':openCommands();break;
  case 'wizard':
   if(!guard())break;
   if(modal.open)modal.close();
   if(P)select('wizard');
   else{kind='wizard';side.classList.remove('show');await wizardView();}
   break;
  case 'close':modal.close();break;
  case 'quit':
   if(!guard()||!confirm('关闭本机工作台服务？'))return;
   await api('quit');dirty=false;
   document.body.innerHTML='<main><h1>工作台已关闭</h1><p>现在可以关闭此标签页。</p></main>';break;
  case 'switch':
   popup(el,info.projects.map(p=>btn('load',esc(p.name),p.id===mid?'tick':'folder','plain',`data-value="${esc(p.id)}"`)).join('')+btn('wizard','新手制作向导','wand','plain')+btn('new','快速新建','plus','plain'));break;
  case 'load':if(guard())await load(value);break;
  case 'new':if(guard())dialog('新建模组项目',`<p>新项目包含晶石、晶石灯和两条示例配方。</p><div class="fields"><label class="wide">模组名称<input id="newName" placeholder="青晶工坊"></label><label class="wide">项目 ID<input id="newId" placeholder="tealcraft" class="mono"></label></div><p>使用 2–32 位小写字母、数字和下划线，以字母开头。</p><div class="actions row"><div class="grow"></div>${btn('close','取消')}${btn('create','创建项目','plus','primary')}</div>`);break;
  case 'create':{
   const id=$('#newId').value.trim();
   await api('create',{mid:id,name:$('#newName').value.trim()});await overview();modal.close();await load(id);toast('项目已创建');break;
  }
  case 'add':popup(el,['characters','weapons','armor','mobs','items','food','blocks','recipes'].map(g=>btn('fresh','新建'+(kinds[g]||'食物'),symbols[g],'plain',`data-group="${g}"`)).join(''));break;
  case 'fresh':if(group==='characters'){if(guard()){const role=await api('role_default');select(group,-1,{...role,id:'',name:'新角色'})}}else if(extraKinds.includes(group))choosePreset(group);else fresh(group);break;
  case 'plugins':case 'reloadPlugins':await overview();pluginPanel();break;
  case 'newPlugin':$('#pluginFile').click();break;
  case 'togglePlugin':await togglePlugin(value);break;
  case 'preset':fromPreset(value,+i);break;
  case 'duplicate':fresh(kind,true);break;
  case 'more':popup(el,btn('duplicate','复制为新资源','copy','plain')+btn('delete','删除资源','trash','plain danger'));break;
  case 'toggle':if(closed.has(group))closed.delete(group);else closed.add(group); tree();break;
  case 'pick':if(guard())select(group,+i);break;
  case 'backups':ensureSaved();await backupView();break;
  case 'restore':ensureSaved();await restoreView(el);break;
  case 'mesh':case 'production':case 'home':case 'settings':case 'history':if(guard())select(act);break;
  case 'geckoExport':saveObject(await api('gecko',{model:draft.model}),(draft.id||'entity')+'.animation.json');break;
  case 'newCombo':case 'singleCombo':case 'removeCombo':case 'exportCombo':case 'importCombo':await comboAction(act);break;
  case 'loadModel':case 'exportModel':case 'removeModel':case 'sampleModel':case 'blankModel':await modelAction(act);break;
  case 'relay':case 'poses':case 'talents':case 'hud':case 'actions':case 'arts':case 'combo':case 'model':case 'edit':case 'json':if(view!==act){
   if(kind==='characters'&&act==='json')stopHero();
   if(view==='json'){
    const old=draft;
    try{parseRaw();if(dirty){
     const doc=clone(P);if(index<0)doc[kind].push(draft);else doc[kind][index]=draft;
     await api('validate',{project:doc});
    }}catch(e){draft=old;throw e}
   }
   if(act==='combo'&&draft.combo)await api('combo',{combo:draft.combo});
   if(act==='combo'&&draft.arts?.air)await api('combo',{combo:draft.arts.air});
   if(act==='model'&&draft.model)await api('model',{model:draft.model,group:kind});
   if(act==='combo')airTrack=false;
   if(kind==='characters')resetHero();view=act;draw();main.scrollTop=0
  }break;
  case 'copy':await navigator.clipboard.writeText($('.sub code').textContent);toast('已复制 ID');break;
  case 'undo':if(index<0&&kind!=='settings')select(firstGroup(),0);else select(kind,index);break;
  case 'save':if(dirty)await save();break;
  case 'delete':{
   const id=P[kind][index].id;
   const refs=['recipes','characters'].includes(kind)?[]:rels(id);
   if(!['recipes','characters'].includes(kind)&&P.mobs.some(m=>m.drop===id&&m.id!==id))throw Error('该资源已被生物设为掉落物，请先更改掉落设置');
   if(refs.length)throw Error(`还有 ${refs.length} 条配方引用此资源，请先修改或删除关联配方。`);
   dialog('删除资源',`<p>确认从项目删除 ${esc(id)}？原文件会备份到 history 目录。</p><div class="actions row"><div class="grow"></div>${btn('close','取消')}${btn('confirmDelete','确认删除','trash','danger')}</div>`);break;
  }
  case 'confirmDelete':await save(true);break;
  case 'smaller':case 'larger':zoom=Math.min(16,Math.max(3,zoom+(act==='larger'?1:-1)));await refreshPic();break;
  case 'style':draft.style=value; mark();$$('.group button').forEach(b=>b.classList.toggle('on',b===el));await refreshPic();break;
  case 'swatch':chooseColor(value);break;
  case 'upload':$('#png').click();break;
  case 'resetPNG':textureEdit=null;mark();draw();break;
  case 'slot':dialog('选择合成材料',`<div class="fields"><label class="wide">材料 ID<input id="material" list="materials" placeholder="minecraft:stone" value="${esc(slots()[i])}"></label>${materials()}</div><p>选择本项目资源，或输入带 minecraft: 前缀的原版物品 ID。</p><div class="actions row">${btn('clearSlot','清空','trash','plain',`data-i="${i}"`)}<div class="grow"></div>${btn('useSlot','放入材料','tick','primary',`data-i="${i}"`)}</div>`);$('#material').select();break;
  case 'clearSlot':case 'useSlot':{
   const v=act==='clearSlot'?'':$('#material').value.trim();
   if(v&&!entry(v)&&!/^minecraft:[a-z0-9_]+$/.test(v))throw Error('请核对材料 ID');
   setSlot(+i,v);modal.close();break;
  }
  case 'check':{
   ensureSaved();el.disabled=true;
   try{
    const project=mid, rev=state.rev, data=await api('check');
    if(project!==mid||rev!==state.rev||dirty)return;
    checksView(data);
   }finally{el.disabled=false}break;
  }
  case 'buildmenu':popup(el,btn('build','构建 JAR','hammer','plain')+btn('test','构建并测试','play','plain')+btn('generate','生成源码','code','plain')+btn('env','构建环境','settings','plain'));break;
  case 'build':case 'test':case 'generate':await build(act);break;
  case 'doctor':case 'env':await overview();if(kind==='home')homeView();envDialog();break;
  case 'online':await build('test',true);break;
  case 'verify':{
   const r=await api('verify',{run});dialog('构建文件校验通过',`<p>${esc(r.jar||'源码快照')}</p>${r.receipt?'<p>已复核 GameTest 原始日志、技术验收回执与 JAR 摘要。</p>':''}<pre>${esc(r.sha256||r.plan)}</pre>`);break;
  }
  case 'err':{
   const r=(await api('history')).find(a=>a.run===run);
   dialog('构建失败',`<pre>${esc(r?.error)}</pre>`,true);break;
  }
  case 'open':toast(await api('open',{run}));break;
 }
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-act]');
 pop.hidden=true;
 if(!side.contains(e.target)&&b?.dataset.act!=='side')side.classList.remove('show');
 if(b&&!working)click(b).catch(error);
});
$('#search').oninput=()=>tree();
let refreshTimeout;
main.addEventListener('input',e=>{
 const el=e.target,k=el.dataset.k;
 if(el.id==='color'||el.classList.contains('hex'))return chooseColor(el.value);
 if(el.id==='raw'){mark();return}
 if(!k)return;
 const value=el.type==='number'?(el.value===''?null:Number(el.value)):el.value;
 mark();
 if(k==='skillType'||k.startsWith('skill.')){editSkill(k,value);return}
 if(k==='species'){
  draft.species=value;draft.damage=value==='cow'?0:(draft.damage||4);draw();return;
 }
 if(k==='type'){
  draft={id:draft.id,result:draft.result,type:value,...(value==='shaped'?{key:{},pattern:['   ','   ','   '],count:1}:value==='shapeless'?{ingredients:[],count:1}:{ingredient:'minecraft:stone',time:{smelting:200,smoking:100,blasting:100,campfire_cooking:600}[value],xp:0})};
  draw();return;
 }
 if(k.startsWith('food.'))draft.food[k.slice(5)]=value;
 else draft[k]=value;
 clearTimeout(refreshTimeout);
 refreshTimeout=setTimeout(()=>refreshPic().catch(error),110);
});
main.addEventListener('change',e=>{
 if(e.target.id!=='png')return;
 const file=e.target.files[0]; if(!file)return;
 if(file.size>4194304||file.type!=='image/png'){toast('请选择 4 MB 以内的 PNG 图片',true);return}
 const reader=new FileReader(),x=draft;
 reader.onload=()=>{if(draft===x){textureEdit=reader.result;mark();draw()}};
 reader.readAsDataURL(file);
});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){pop.hidden=true;side.classList.remove('show')}
 if(modal.open)return;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&P&&!working){e.preventDefault();openCommands();return}
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){
  e.preventDefault();if(dirty)save().catch(error);
 }
 if(e.key==='/'&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)){
  e.preventDefault();side.classList.add('show');$('#search').focus();
 }
});
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=true}});
(async()=>{
 await overview();await poll();
 const first=info.projects.find(x=>x.id===location.hash.slice(1))||info.projects.find(x=>x.id==='sunmint')||info.projects[0];
 if(first)await load(first.id);
 else{$('#switch').textContent='新建项目';kind='wizard';await wizardView()}
})().catch(error);
