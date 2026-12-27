'use strict';
function homeView(){
 const root=mid,doctor=info.doctor,library=projectLibrary();
 const categories=['weapons','characters','items','blocks','mobs','armor','recipes'];
 const shortcuts=[
  ['wizard','wand','新手制作向导','从模板开始，制作第一个模组'],
  ['production','flow','多 AI 自动制作','从需求、评审到构建测试'],
  ['mesh','cube','模型与动作','导入 PMX、VMD 和贴图']
 ];
 main.innerHTML=`<div class="desk">
  <div class="forgeHero">
   <div class="forgeSky" aria-hidden="true"></div>
   <div class="forgeCopy">
    <div class="forgeEyebrow"><i></i> 当前项目 <span>/</span> <code>${esc(mid)}</code></div>
    <h1>${esc(P.name)}</h1>
    <p>v${esc(P.version)}<span>·</span>NeoForge 1.21.1<span>·</span>${library.length} 项资源</p>
    <div class="forgeActions">${btn('add','添加资源','plus','primary')}${btn('test','构建并测试','play')}${bare('settings','settings','项目设置')}</div>
   </div>
  </div>
  <div class="startGrid">${shortcuts.map(([action,ico,label,note])=>
    `<button data-act="${action}"><span class="toolIcon">${ic(ico)}</span><span><b>${label}</b><small>${note}</small></span>${ic('right')}</button>`).join('')}</div>
  <div class="deskGrid">
   <div class="deskLibrary">
    <div class="deskHead"><h2>资源库 <small>${library.length}</small></h2>${btn('commands','查找资源','search','plain')}</div>
    <div id="shelves" aria-label="资源分类">${categories.map(g=>`<button data-shelf="${g}">${kinds[g]}<small>${P[g].length}</small></button>`).join('')}</div>
    <div id="assets30"></div>
   </div>
   <div class="deskSide">
    <div class="deskPanel">
     <div class="deskHead"><h2>构建环境</h2><span class="readiness ${doctor.ok?'':'missing'}"><i></i>${doctor.ok?'就绪':'待配置'}</span></div>
     <div class="envLine">${ic('tools')}<span>${doctor.java?'JDK 21':'需要 JDK 21'}</span><small>${doctor.ok?'Gradle 9.2.1':'尚未就绪'}</small></div>
     <div class="envLine">${ic('cube')}<span>NeoForge</span><small>21.1.268</small></div>
     <div class="deskButtons">${btn('env','环境配置','settings')}${btn('check','发布前检查','check')}</div>
    </div>
    <div class="deskPanel">
     <div class="deskHead"><h2>最近构建</h2>${btn('history','全部记录','right','plain')}</div>
     <div id="deskRuns">正在读取记录…</div>
    </div>
    <div class="deskLinks">${btn('backups','恢复配置','history','plain')}${btn('plugins','插件管理','plugin','plain')}</div>
   </div>
  </div></div>`;
 function shelf(group,limit=8){
  $$('#shelves button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.shelf===group)));
  const items=library.filter(x=>x.group===group);
  $('#assets30').innerHTML=`<div class="assetGrid">${items.slice(0,limit).map(x=>
   `<button class="assetTile" data-act="pick" data-group="${group}" data-i="${x.index}" title="${esc(x.title+' · '+x.id)}">
     <span class="assetArt">${x.icon}</span><span class="assetLabel"><b>${esc(x.title)}</b><small>${esc(x.id)}</small></span>
    </button>`).join('')}
    ${items.length<=limit?`<button class="assetTile addAsset" data-act="fresh" data-group="${group}">${ic('plus')}新增${kinds[group]}</button>`:''}
   </div>${items.length>limit?'<button id="more30" class="plain">显示更多 · 还有 '+(items.length-limit)+' 项</button>':''}`;
  const more=$('#more30');if(more)more.onclick=()=>shelf(group,limit+24);
 }
 $('#shelves').onclick=e=>{const g=e.target.closest('button')?.dataset.shelf;if(g)shelf(g);};
 shelf(categories.find(g=>P[g].length)||'items');
 const box=$('#deskRuns');
 api('history').then(rows=>{
  if(!box.isConnected||mid!==root)return;
  box.innerHTML=rows.slice(0,3).map(r=>`<button class="run30 plain" data-act="history">
    <span class="${r.state==='success'?'good':'danger'}">${ic(r.state==='success'?'tick':'x')}</span>
    <span><b>${esc(modes[r.mode]||'构建')} · ${esc(r.run)}</b><small>${esc(r.date||'')}</small></span>${ic('right')}</button>`).join('')
    ||`<div class="firstRun">${ic('file')}<span>还没有构建记录。<br>可先生成源码，无需安装 JDK。</span></div>${btn('generate','生成源码','code','makeSource')}`;
 }).catch(()=>{if(box.isConnected)box.textContent='读取失败，请打开构建记录。';});
 const desk=main.querySelector('.desk');
 // Keep a project open on Home in sync if a background batch writes it.
 async function refreshBatch(){
  if(!desk.isConnected||mid!==root)return;
  const job=await api('auto_status');
  if(!desk.isConnected||mid!==root)return;
  if(job.applied&&state.rev!==job.applied){
   const current=await api('load');
   if(!desk.isConnected||mid!==root||dirty)return;
   if(current.rev!==state.rev){
    apply(current);tree();homeView();return;
   }
  }
  if(!['running','stopping'].includes(job.state)){
   if(desk.querySelector('.liveProduction'))homeView();
   return;
  }
  let link=desk.querySelector('.liveProduction');
  if(!link){
   link=document.createElement('button');
   link.className='liveProduction';link.dataset.act='production';desk.prepend(link);
  }
  link.innerHTML=`${ic('flow')} 自动制作 · ${esc(job.message)} ${job.done}/${job.total} ${ic('right')}`;
  setTimeout(()=>refreshBatch().catch(error),2400);
 }
 refreshBatch().catch(error);
}

async function backupView(){
 const project=mid, rev=state.rev, rows=await api('backups');
 if(mid!==project||state.rev!==rev||dirty)return;
 dialog('恢复项目配置',`<p>${esc(P.name)} · 显示最近 40 个可读取的保存前备份。恢复仅替换 project.json，当前 PNG 贴图和构建记录保持不变。</p>
 <div class="mf-list">${rows.map(r=>`<div class="mf-row"><div><b>${esc(r.date)}</b><small>${esc(r.name)} · v${esc(r.version)} · ${r.count} 项 · ${esc(r.key.slice(-8))}</small></div>
 ${btn('restore','恢复','history','','data-key="'+esc(r.key)+'" data-rev="'+rev+'" data-mid="'+esc(project)+'"')}</div>`).join('')||'<p>还没有备份。首次保存后可在此恢复。</p>'}</div>`,true);
}
async function restoreView(el){
 const {key,rev,mid:id}=el.dataset;
 if(id!==mid||rev!==state.rev)throw Error('当前项目已变化，请重新打开备份列表');
 if(!confirm('恢复 '+el.closest('.mf-row').querySelector('b').textContent+' 的配置？恢复前会备份当前配置。PNG 贴图保持不变。'))return;
 working=true;el.disabled=true;
 try{
  const data=await api('restore',{key,rev,mid:id});
  apply(data);$('#search').value='';modal.close();select('home');toast('配置已恢复，建议重新检查项目');
  await overview();
 }finally{el.disabled=false;working=false}
}
function checksView(data){
 const labels={error:'阻塞',warn:'留意',ok:'通过'};
 const n=key=>data.checks.filter(x=>x.level===key).length;
 dialog('发布前检查',`<p>${esc(P.name)} · ${data.tasks} 个生成任务 · ${data.files} 个文件 · ${n('error')} 项阻塞 · ${n('warn')} 项提醒</p>
 <div class="mf-list">${data.checks.map(x=>`<div class="mf-row"><span class="mfhome-badge mfhome-${x.level==='error'?'fail':x.level}">${labels[x.level]}</span><div><b>${esc(x.title)}</b><small>${esc(x.detail)}</small></div></div>`).join('')}</div>
 <p>${info.catalog.length?'已校验原版材料索引。':'缺少材料索引，仅校验 ID 格式。'}静态检查无法验证画面和玩法，请构建后进游戏复核。</p>
 <details><summary>查看生成指纹</summary><pre>${esc(data.fingerprint)}</pre></details>
 <div class="actions row">${btn('close','完成')}<div class="grow"></div>${btn('generate','生成源码','code')}${n('error')?btn('env','配置环境','settings','primary'):btn('test','构建并测试','play','primary')}</div>`,true);
}
