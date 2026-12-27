'use strict';
const prodNames={character:'角色',weapon:'武器',mob:'生物',tree:'技能树',animation:'骨骼动画',review:'交叉评审'};
const prodStates={queued:'待派发',sending:'待核实',running:'生成中',failed:'失败',done:'已完成',rejected:'未通过'};
let prodBatch,prodInfo,prodAudit,prodEpoch=0;
function prodSelect(id,label,values,chosen){
 return `<div class="prod-field"><label for="${id}">${label}</label><select id="${id}">${options(values,chosen)}</select></div>`;
}
function productionForm(){
 const list=prodInfo.agents, agents=Object.fromEntries(list.map(a=>[a.id,a.label]));
 const target=Object.fromEntries([['@new','本批新角色'],...P.characters.map(c=>['characters/'+c.id,c.name])]);
 const roles=['character','weapon','mob','tree','animation'];
 const templates={character:'hero',weapon:'sword',mob:'mob',tree:'flow',animation:'play'};
 const rows=roles.map((k,i)=>`<div class="prod-task"><input type="checkbox" id="p-${k}" value="${k}" ${i<2?'checked':''}>
  <label for="p-${k}">${ic(templates[k])} ${prodNames[k]}</label>
  <select id="pa-${k}" aria-label="${prodNames[k]}作者">${options(agents,list[i%Math.max(1,list.length-1)]?.id)}</select></div>`).join('');
 return `<div class="prod-card"><h2>${ic('flow')} 制作需求</h2>
 <div class="prod-field"><textarea aria-label="制作需求" id="prodText" maxlength="1500" placeholder="例如，设计一名森林守卫和一把带横扫技能的长剑，使用松绿色与铜色。"></textarea></div>
 <div class="prod-row"><h2>工单分配</h2><span class="prod-hint">每轮最多并行 2 单</span></div>
 ${rows}
 <div class="prod-row" id="prodTarget">${prodSelect('p-owner','技能树与动画目标',target,'@new')}
 ${prodSelect('p-slot','动作槽',{idle:'待机',walk:'行走',attack:'攻击',dodge:'闪避',charge:'蓄力',ultimate:'大招'},'attack')}</div>
 ${prodSelect('p-review','独立评审 · 使用其他入口',agents,list.at(-1)?.id)}
 <div class="prod-actions">${btn('prod_plan','生成制作计划','flow','primary',list.length<2?'disabled':'')}<span class="prod-hint">仅本地规划，不消耗额度</span></div>
 ${list.length<2?'<p id="prodUnavailable">批量生产至少需要两个可用的 Foreman 入口，仍可使用右侧本地工具。</p>':''}</div>`;
}
function productionBoard(b){
 const active=autoBusy()&&autoRun.id===b.id;
 if(active)b={...b,rows:b.rows.map((r,i)=>({...r,...autoRun.rows[i]}))};
 const row=b.rows.at(-1), busy=b.rows.some(x=>x.state==='running');
 const cards=b.rows.map(x=>`<div class="prod-task"><div><strong>${prodNames[x.kind]}</strong> · ${esc(autoLabel(x.agent))}
 <small>${esc(x.job|| (x.deps.length?'依赖 '+x.deps.map(k=>prodNames[k]).join('、'):'独立工单'))}</small>
 ${x.error?`<small class="err">${esc(x.error)}</small>`:''}</div>
 <span class="prod-pill ${x.state==='done'?'ok':['rejected','failed'].includes(x.state)?'bad':'wait'}">${prodStates[x.state]}</span></div>`).join('');
 const previews=Object.entries(b.previews).map(([k,p])=>`<details><summary>${prodNames[k]} · ${esc(p.id)}　查看草稿</summary><pre class="prod-log">${esc(str(p.value))}</pre></details>`).join('');
 if(active)return `<div class="prod-card"><h2>制作进度 · ${esc(b.plan.slice(0,10))}</h2>${autoPanel(b)}${cards}</div>`;
 const actions=b.blocked?esc(b.blocked)+'。请归档后重新规划。':b.applied?btn('test','构建并测试','play','primary'):b.stale?'项目已变化，请归档后重新规划。':
  busy?btn('prod_poll','刷新工单','history','primary'):b.wave.length?btn('prod_preview','预览本轮发送内容','right','primary'):
  row.state==='done'?btn('prod_apply','确认写入项目','save','primary'):row.state==='rejected'?'评审未通过。请归档后调整制作要求。':'派发状态待核实，请先检查 Foreman 本机记录。';
 return `<div class="prod-card"><h2>当前批次 · ${esc(b.plan.slice(0,10))}</h2><p>${esc(b.text)}</p>${autoPanel(b)}${cards}
 ${previews}${row.answer&&!autoRun?.note?`<p>独立评审意见　${esc(row.answer.note)}</p>`:''}
 ${b.applied?'<p>已写入并备份，可在首页恢复配置。</p>':''}
  ${canAutomate(b)?`<div class="autoNote"><b>全流程自动制作</b><p>按计划制作与评审，自动备份写入并构建。也可以按下方按钮逐轮操作。</p>${btn('auto_preview','自动制作并测试','spark','primary')}</div>`:''}
 <div class="prod-actions">${actions}${btn('prod_close','归档批次')}</div>
 <p class="prod-hint">工单与结果保存在本机。刷新只取回已有结果，不会自动重试。</p></div>`;
}
function prodRender(){
 const b=prodBatch;
 const step=autoBusy()?(autoRun.applied?4:autoRun.stage==='apply'?3:autoRun.done>=autoRun.total-1?2:1):!b?0:b.applied?4:b.rows.at(-1).state==='done'?3:b.rows.slice(0,-1).every(r=>r.state==='done')?2:1;
 main.innerHTML=`<div class="prod"><div class="prod-title"><div><h1>多 AI 生产中心</h1>
 <p>${esc(P.name)}　/　MC-Factory Toolchain　·　NeoForge 1.21.1</p></div>
 <div class="prod-actions">${btn('ai','单项 AI 助手','hero')}${btn('history','构建记录','history')}</div></div>
 <div class="prod-steps">${['规划工单','分批制作','独立评审','备份写入','构建验收'].map((name,i)=>`<span class="${i===step?'active':i<step?'done':''}">${name}</span>`).join('')}</div>
 <div class="prod-grid"><div>${b?productionBoard(b):productionForm()}</div>
 <div class="prod-side">
 <div id="prodEngines" class="prod-card"><div class="prod-row"><h2>${ic('plugin')} Foreman</h2><span class="prod-pill ${prodInfo.agents.length?'ok':'wait'}">${prodInfo.agents.length} 个入口</span></div>
 <p id="prodNotice">${esc(prodInfo.message)}</p><p class="prod-hint">先在本地生成计划，再选择自动制作或逐轮确认。作者与评审使用不同入口。</p></div>
 <div class="prod-card"><h2>${ic('cube')} 模型与动作检查</h2>
 <p>本机读取 PMX、VMD 或 ZIP，检查骨骼、动作轨道和贴图引用。此处只做清点。需要绑定玩家角色时，请使用模型与动作转换。</p>
 <input hidden id="prodFile" type="file" accept=".zip,.pmx,.vmd">
 <div class="prod-actions">${btn('prod_file','选择文件','folder')}${btn('prod_sources','扫描 sources')}${btn('mesh','转换模型','cube')}</div>
 <p class="prod-hint">文件上限 8 MiB。更大的模型请解压至项目下的 sources 目录。</p></div>
 <div class="prod-card"><h2>${ic('check')} 构建验收</h2>
 <p>测试通过后，在构建目录中生成 GameTest 报告和技术验收回执。素材许可需单独确认。</p>
 <div class="prod-actions">${btn('check','发布前检查','check')}${btn('test','构建并测试','play')}</div></div></div></div></div>`;
 if(!b){
  const show=()=>{$('#prodTarget').hidden=!$('#p-tree').checked&&!$('#p-animation').checked;
   $('#p-slot').disabled=!$('#p-animation').checked;
   if(!$('#p-character').checked&&$('#p-owner').value==='@new'&&P.characters.length)$('#p-owner').selectedIndex=1};
  for(const k of ['tree','animation','character'])$('#p-'+k).onchange=show;
  show();
 }
 $('#prodFile').onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  e.target.value='';
  if(file.size>8388608)return toast('文件超过 8 MiB，请使用项目 sources 目录',true);
  const reader=new FileReader(),epoch=prodEpoch;
  reader.onerror=()=>toast('无法读取文件',true);
  reader.onload=()=>{if(epoch===prodEpoch&&kind==='production')prodScan({name:file.name,data:reader.result.split(',')[1]}).catch(error)};
  reader.readAsDataURL(file);
 };
}
async function productionView(){
 const epoch=++prodEpoch;
 main.innerHTML='<p>正在检测本机 Foreman，读取批次记录…</p>';
 const project=mid;
 clearTimeout(autoTimer);
 const current=await api('auto_status');
 if(!autoHere(epoch,project))return;
 autoRun=current;
 if(current.applied&&current.applied!==state.rev){
  const loaded=await api('load');
  if(!autoHere(epoch,project)||dirty)return;
  apply(loaded);tree();
 }
 if(current.external){
  main.innerHTML=`<div class="prod"><div class="prod-card">${autoPanel(current)}</div></div>`;
  prodBatch=current;watchAuto(epoch,project);return;
 }
 const b=await api('prod_status');
 if(!autoHere(epoch,project))return;
 prodInfo={agents:[],message:'正在检测入口，期间可填写需求、检查素材或构建项目。'};
 prodBatch=b;prodRender();watchAuto(epoch,project);
 const info=await api('ai_info');
 if(epoch!==prodEpoch||kind!=='production')return;
 const order=['doubao_kimi','opencode','codex','kiro','antigravity','dsh_codearts','doubao_work'];
 info.agents.sort((a,b)=>order.indexOf(a.id)-order.indexOf(b.id));
 prodInfo=info;
 const badge=$('#prodEngines .prod-pill'),list=info.agents;
 badge.textContent=list.length+' 个入口';
 badge.className='prod-pill '+(list.length?'ok':'wait');
 $('#prodNotice').textContent=info.message;
 if(!$('#prodText')){prodRender();return;}
 {
   const choices=Object.fromEntries(list.map(a=>[a.id,a.label]));
   $$('.prod-task select').forEach((sel,i)=>sel.innerHTML=options(choices,list[i%Math.max(1,list.length-1)]?.id));
   $('#p-review').innerHTML=options(choices,list.at(-1)?.id);
   if(list.length>=2){$('[data-act="prod_plan"]').disabled=false;$('#prodUnavailable')?.remove()}
 }
}
async function prodScan(payload){
 const epoch=prodEpoch;
 const m=await api('prod_audit',payload);
 if(epoch!==prodEpoch||kind!=='production')return;
 prodAudit=m;
 const t=m.totals;
 dialog('模型与动作检查',`<p>模型 ${t.model_files}　骨骼 ${t.bones}　动作轨道 ${t.animation_tracks}　骨骼关键帧 ${t.motion_records}</p>
 <p>${m.warnings.length?'请检查异常与来源授权':'未发现解析或路径异常，仍需确认授权'}</p>
 <pre class="prod-log">${esc(str({audit:m.audit,files:m.files,warnings:m.warnings}))}</pre>
 <div class="actions row">${btn('close','完成')}${btn('prod_download','保存清单','save','primary')}</div>`,true);
}
async function productionAction(act,el){
 ensureSaved();
 const b=prodBatch;
 if(act==='prod_file')return $('#prodFile').click();
 if(act==='prod_sources')return prodScan({});
 if(act==='prod_download'){
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob([str(prodAudit)],{type:'application/json'}));link.download='model_manifest.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);return;
 }
 if(act==='prod_preview'){
  dialog('确认本轮工单',`<p>Foreman 会在本机明文保存任务。所选服务可能使用云端额度，请检查以下内容后再确认。</p>${b.wave.map(w=>`<h3>${prodNames[w.kind]} · ${esc(w.agent)}</h3><pre class="prod-log">${esc(w.prompt)}</pre>`).join('')}
   <div class="actions row">${btn('close','取消')}${btn('prod_send','确认发送 '+b.wave.length+' 单','right','primary')}</div>`,true);return;
 }
 let args={id:b?.id,proof:b?.proof};
 if(act==='prod_plan'){
  const routes={};for(const input of $$('.prod-task input:checked'))routes[input.value]=$('#pa-'+input.value).value;
  args={routes,text:$('#prodText').value,target:$('#p-owner').value,slot:$('#p-slot').value,reviewer:$('#p-review').value};
 }
 if(act==='prod_close'&&!confirm('归档后本页不再跟踪此批次。已发送的任务仍可能运行并计费，确定归档？'))return;
 if(act==='prod_apply'&&!confirm('确认整批写入当前项目？已有配置会自动备份。'))return;
 working=true;el.disabled=true;
 try{
  const data=await api(act,args);
  modal.close();
  if(act==='prod_apply'){
   apply(data);tree();toast('已写入并备份项目');prodBatch=await api('prod_status');
  }else prodBatch=data;
  if(act==='prod_close'||act==='prod_plan')autoRun=null;
  prodRender();
 }finally{working=false;el.disabled=false}
}
