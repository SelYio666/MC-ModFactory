'use strict';
let autoRun=null,autoTimer,autoSeq=0;
const autoBusy=()=>['running','stopping'].includes(autoRun?.state);
const autoHere=(epoch,project)=>epoch===prodEpoch&&kind==='production'&&mid===project;
const canAutomate=b=>!b.blocked&&!b.applied&&!b.stale&&b.rows.every(x=>['running','queued','done'].includes(x.state));
function autoLabel(agent){
 return prodInfo.agents.find(x=>x.id===agent)?.label||({doubao_kimi:'豆包工作 · Kimi K3.2 Flash',doubao_work:'豆包工作 · DeepSeek V4.1 Flash'})[agent]||agent;
}
function autoPanel(b){
 const r=autoRun;
 if(!r||r.id!==b.id)return '';
 const active=autoBusy(),ok=r.state==='success';
 const title=({running:'自动制作中',stopping:'正在停止',stopped:'已停止',interrupted:'上次制作中断',failed:'制作未完成',success:'自动制作完成'})[r.state];
 return `<div class="autoNote ${active||ok?'':'fail'}" role="status">
  <b>${esc(title)}　${r.done} / ${r.total} 单</b>
  <p>${esc(r.message)}</p>
  ${active?`<progress aria-label="已完成工单" value="${r.done}" max="${r.total}"></progress>`:''}
  <small>${r.mode==='test'?'构建 JAR 并运行 GameTest':'仅生成源码'}${r.online?' · 允许下载依赖':''}${r.repaired?' · 已用一次修正':''}${r.applied?' · 已备份并写入':''}</small>
  ${r.note?`<p>评审意见　${esc(r.note)}</p>`:''}
  ${r.run?`<div class="prod-actions">${btn('history','查看构建 '+esc(r.run),'history')}${ok?btn('open','打开目录','folder','primary',`data-run="${esc(r.run)}"`):''}</div>`:''}
  ${active&&!r.external?`<div class="prod-actions">${btn('auto_stop','停止后续步骤','x','',r.state==='stopping'?'disabled':'')}</div>`:''}
 </div>`;
}
function confirmAuto(b){
 const remaining=b.rows.filter(r=>r.state==='queued');
 const extra=remaining.some(r=>r.kind!=='review')||b.rows.some(r=>r.kind!=='review'&&r.state==='running');
 dialog('自动制作 · 确认范围',`<p>${esc(P.name)}　/　${esc(b.text)}</p>
 <div class="autoNote">${b.rows.map(r=>`<div>${prodNames[r.kind]}　${esc(autoLabel(r.agent))}　<small>${prodStates[r.state]}</small></div>`).join('')}</div>
 <p>将继续提交 ${remaining.length} 单。Foreman 会在本机明文保存任务，所选服务可能消耗云端额度。后续工单会使用需求、项目上下文和前序草稿。全部校验和独立评审通过后，自动备份并写入当前项目。</p>
 ${b.wave.map(w=>`<details><summary>查看本轮提示词 · ${prodNames[w.kind]}</summary><pre class="prod-log">${esc(w.prompt)}</pre></details>`).join('')}
 <div class="autoChoices">
 <select id="autoMode" aria-label="最终交付"><option value="test">构建 JAR 并运行 GameTest</option><option value="generate">仅生成工程源码</option></select>
 <label><input type="checkbox" id="autoOnline">允许联网下载构建依赖</label>
 ${extra?'<label><input type="checkbox" id="autoRepair">草稿校验失败时，允许原作者额外修正一次（整批最多加 1 单）</label>':''}</div>
 <small>可随时停止后续步骤。已发出的任务仍可能计费。构建失败会保留已写入的项目，可从首页恢复备份。</small>
 <div class="actions row">${btn('close','取消')}${btn('auto_start','确认并自动制作','play','primary')}</div>`,true);
 $('#autoMode').onchange=e=>{const x=$('#autoOnline');x.disabled=e.target.value!=='test';if(x.disabled)x.checked=false;};
}
async function watchAuto(epoch,project){
 clearTimeout(autoTimer);
 if(!autoHere(epoch,project)||!autoBusy())return;
 const ticket=++autoSeq;
 autoTimer=setTimeout(async()=>{
  if(!autoHere(epoch,project)||ticket!==autoSeq)return;
  try{
   const r=await api('auto_status');
   if(!autoHere(epoch,project)||ticket!==autoSeq)return;
   if(!['running','stopping'].includes(r.state)||r.id!==prodBatch?.id||Boolean(r.external)!==Boolean(autoRun.external)){
    await productionView();
    if(kind==='production'&&mid===project){await overview();await poll();}
    return;
   }
   if(JSON.stringify(r)!==JSON.stringify(autoRun)){autoRun=r;
    if(r.external)main.innerHTML=`<div class="prod"><div class="prod-card">${autoPanel(r)}</div></div>`;
    else prodRender();
   }
  }catch(err){if(autoHere(epoch,project))error(err);}
  if(autoHere(epoch,project)&&ticket===autoSeq)watchAuto(epoch,project);
 },1600);
}
async function autoAction(act,el){
 ensureSaved();
 const b=prodBatch,epoch=prodEpoch,project=mid;
 if(!b||kind!=='production')return;
 if(act==='auto_preview')return confirmAuto(b);
 if(act==='auto_stop'&&!confirm('停止后续步骤？已发送的任务仍可能计费，已开始的写入或构建不会回滚。'))return;
 const args={id:b.id};
 if(act==='auto_start')Object.assign(args,{plan:b.plan,proof:b.proof,confirmed:true,mode:$('#autoMode').value,
  online:$('#autoOnline').checked,repair:Boolean($('#autoRepair')?.checked)});
 working=true;el.disabled=true;clearTimeout(autoTimer);++autoSeq;
 try{
  const r=await api(act,args);
  if(!autoHere(epoch,project))return;
  modal.close();autoRun=r;prodRender();
 }finally{
  working=false;el.disabled=false;
  if(autoHere(epoch,project))watchAuto(epoch,project);
 }
}
