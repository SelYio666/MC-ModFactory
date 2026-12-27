'use strict';
function projectLibrary(){
 return ['characters',...groups,'recipes'].flatMap(group=>P[group].map((item,index)=>{
  const recipe=group==='recipes', id=item.id, title=recipe?recipeName(item):item.name;
  const src=iconOf(recipe?item.result:id);
  return {group,index,title,id,icon:src?sprite(src):ic(recipe?recipeIcon(item):symbols[group]),
          match:[id,title,item.en,kinds[group]].join(' ').toLowerCase()};
 }));
}

// A single keyboard search across local resources, pages and projects.
function openCommands(){
 const items=[
  ...['home','wizard','production','mesh','history','settings'].map(act=>({
   act,icon:ic(({home:'grid',wizard:'wand',production:'flow',mesh:'cube'})[act]||act),
   title:kinds[act],sub:'工作台',match:kinds[act].toLowerCase()
  })),
  ...projectLibrary().map(x=>({...x,act:'pick',sub:kinds[x.group]+' · '+x.id})),
  ...info.projects.filter(p=>p.id!==mid).map(p=>({act:'load',value:p.id,title:p.name,icon:ic('folder'),
    sub:'切换项目 · '+p.id,match:(p.name+' '+p.id).toLowerCase()}))
 ];
 dialog('快速查找','<input id="cmdSearch" type="search" aria-label="快速查找" placeholder="输入资源名、项目 ID 或功能名称" autocomplete="off"><div id="cmdRows" role="listbox" aria-label="结果"></div><small>↑ ↓ 选择　Enter 打开　Esc 关闭</small>');
 const field=$('#cmdSearch'),rows=$('#cmdRows');
 let chosen=0,result=[];
 function choose(n){
  if(!result.length)return;
  chosen=(result.length+n)%result.length;
  [...rows.children].forEach((b,i)=>b.setAttribute('aria-selected',i===chosen));
  rows.children[chosen].scrollIntoView({block:'nearest'});
 }
 function search(){
  const term=field.value.trim().toLowerCase();
  result=items.filter(x=>x.match.includes(term)).slice(0,60);
  rows.innerHTML=result.map((x,i)=>`<button data-index="${i}" role="option" class="plain">${x.icon}<span class="ell">${esc(x.title)}</span><small>${esc(x.sub)}</small></button>`).join('')||'<p>没有匹配项，请尝试短一些的名称。</p>';
  choose(0);
 }
 function activate(i){
  const x=result[i];if(!x)return;
  modal.close();
  const button=document.createElement('button');
  for(const k of ['act','value','group'])if(x[k])button.dataset[k]=x[k];
  if(x.index!==undefined)button.dataset.i=x.index;
  click(button).catch(error);
 }
 field.oninput=search;
 field.onkeydown=e=>{
  if(e.key==='Enter'&&!e.isComposing){e.preventDefault();activate(chosen);}
  if(['ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();choose(chosen+(e.key==='ArrowUp'?-1:1));}
 };
 rows.onclick=e=>{const i=e.target.closest('button')?.dataset.index;if(i!==undefined)activate(+i);};
 search();field.focus();
}
