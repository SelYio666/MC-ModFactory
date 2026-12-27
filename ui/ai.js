const MFAI_SLOTS = ['idle', 'walk', 'attack', 'dodge', 'charge', 'ultimate'];
const MFAI_KINDS = {
  character: { label: '角色', ph: '描述角色定位、属性、机制与战斗风格…', ex: ['银发青衣的山林守卫，防御优先', '深蓝重甲剑士，带减伤与回血技能'] },
  weapon: { label: '武器', ph: '描述武器类型、材质、属性和右键技能…', ex: ['钻石长剑，右键横扫半径 4 格', '金色战斧，右键震荡周围敌怪'] },
  mob: { label: '生物', ph: '描述生物原型、颜色、生命、速度与攻防…', ex: ['紫色晶体蜘蛛，生命 32，速度 0.35', '以僵尸为原型的高防御守卫'] },
  tree: { label: '技能树', ph: '描述分支主题、成长节奏与核心被动…', ex: ['四个节点，增伤和减伤两条分支', '先击杀回血，再命中回能'] },
  animation: { label: '骨骼动画', ph: '描述动作节奏、前摇、打击感与收招…', ex: ['干脆的三段横斩，收刀停顿明显', '低重心冲刺后腾空砸地冲击'] },
  diagnose: { label: '编译诊断', ph: '补充报错上下文或期望修复方式（可选）…', ex: ['定位报错根因并给出最小修复方案', '检查类签名与资源路径冲突'] },
};
let mfaiSeq = 0;

async function openAIStudio(initial = 'character', log = '', job = '') {
  const sid = ++mfaiSeq, initKind = MFAI_KINDS[initial] ? initial : 'character';
  const kindOpts = Object.entries(MFAI_KINDS).map(([k, v]) => `<option value="${k}"${k === initKind ? ' selected' : ''}>${esc(v.label)}</option>`).join('');
  dialog('AI 助手', `<div id="mfai-root" class="mfai">
    <div id="mfai-note" class="mfai-note">生成内容先经过本地校验，应用后仍需保存。请勿填写密钥或私人信息。</div>
    <div class="mfai-grid">
      <label class="mfai-f"><span>任务类型</span><select id="mfai-kind">${kindOpts}</select></label>
      <label class="mfai-f"><span>AI 引擎</span><select id="mfai-agent"><option value="">加载中…</option></select></label>
      <label class="mfai-f" id="mfai-tw" hidden><span>目标资源</span><select id="mfai-target"></select></label>
      <label class="mfai-f" id="mfai-sw" hidden><span>动作槽</span><select id="mfai-slot"></select></label>
    </div>
    <label class="mfai-f"><span>需求描述</span><textarea id="mfai-text" rows="3" maxlength="1800"></textarea></label>
    <div id="mfai-ex" class="mfai-ex"></div>
    <label class="mfai-f" id="mfai-lw" hidden><span>编译日志（可编辑）</span><textarea id="mfai-log" rows="5" class="mfai-mono"></textarea></label>
    <label class="mfai-auto" id="mfai-auto-box" hidden><input type="checkbox" id="mfai-auto">本次会话内，自动向选定入口发送本项目失败构建的脱敏摘要</label>
    <div class="mfai-bar">
      <button type="button" id="mfai-prev" class="mfai-btn">预览发送内容</button>
      <button type="button" id="mfai-run" class="mfai-btn mfai-pri" disabled>确认发送</button>
      <button type="button" id="mfai-apply" class="mfai-btn mfai-ok" hidden disabled>应用到当前草稿</button>
      <span id="mfai-st" class="mfai-st"></span>
    </div>
    <section id="mfai-pbox" class="mfai-box" hidden><div class="mfai-hd">实际发送提示词（只读）</div><pre id="mfai-ppre" class="mfai-pre"></pre></section>
    <section id="mfai-rbox" class="mfai-box" hidden><div id="mfai-rsum" class="mfai-hd"></div><pre id="mfai-rpre" class="mfai-pre"></pre></section>
    <div id="mfai-recent" class="mfai-ex"></div>
  </div>`, true);

  const root = $('#mfai-root'), noteEl = $('#mfai-note'), kindEl = $('#mfai-kind'), agentEl = $('#mfai-agent'),
    tw = $('#mfai-tw'), targetEl = $('#mfai-target'), sw = $('#mfai-sw'), slotEl = $('#mfai-slot'),
    textEl = $('#mfai-text'), exEl = $('#mfai-ex'), lw = $('#mfai-lw'), logEl = $('#mfai-log'),
    btnPrev = $('#mfai-prev'), btnRun = $('#mfai-run'), btnApply = $('#mfai-apply'), stEl = $('#mfai-st'),
    pbox = $('#mfai-pbox'), ppre = $('#mfai-ppre'), rbox = $('#mfai-rbox'), rsum = $('#mfai-rsum'), rpre = $('#mfai-rpre');
  if (!root) return;
  const auto=$('#mfai-auto'), recent=$('#mfai-recent');
  let autoAgent='';
  logEl.value = String(log ?? '');

  let busy = false, hasAgent = false, draft = null, token = '', targets = [];
  const alive = () => sid === mfaiSeq && root.isConnected && (!modal || modal.open !== false);
  const setSt = (msg, cls = '') => { stEl.textContent = msg; stEl.className = 'mfai-st' + (cls ? ' mfai-st-' + cls : ''); };
  const invalidate = () => { token='';btnApply.hidden=true;rbox.hidden=true;$('#modal .err').textContent=''; draft = null; pbox.hidden = true; btnRun.disabled = true; btnRun.textContent = '确认发送'; };
  const setBusy = (on, msg) => {
    busy = on;
    auto.disabled=on||(!hasAgent&&!autoAgent);
    recent.querySelectorAll('button').forEach(el=>el.disabled=on);
    root.classList.toggle('mfai-busy', on);
    [kindEl, agentEl, targetEl, slotEl, textEl, logEl].forEach(el => { el.disabled = on; });
    exEl.querySelectorAll('button').forEach(b => { b.disabled = on; });
    btnPrev.disabled = on || !hasAgent;
    btnRun.disabled = on || !hasAgent || !draft;
    btnApply.disabled = on || !token;
    if (msg != null) setSt(msg, on ? 'run' : '');
  };
  const syncSlots = () => {
    const cur = slotEl.value, list = (targets.find(t => t.val === targetEl.value) || {}).slots || [];
    slotEl.innerHTML = list.length ? list.map(s => `<option value="${esc(s)}">${esc(s)}</option>`).join('') : '<option value="">无可用槽位</option>';
    if (list.includes(cur)) slotEl.value = cur;
  };
  const syncKind = () => {
    const k = kindEl.value, cfg = MFAI_KINDS[k];
    const chars = Array.isArray(P?.characters) ? P.characters : [], mobs = Array.isArray(P?.mobs) ? P.mobs : [];
    textEl.placeholder = cfg.ph;
    exEl.innerHTML = '<span class="mfai-exl">示例</span>' + cfg.ex.map((s, i) => `<button type="button" class="mfai-chip" data-i="${i}">${esc(s)}</button>`).join('');
    $('#mfai-auto-box').hidden=k!=='diagnose';
    lw.hidden = k !== 'diagnose'; tw.hidden = k !== 'tree' && k !== 'animation'; sw.hidden = k !== 'animation';
    targets = k === 'tree'
      ? chars.map(c => ({ val: `characters/${c.id}`, label: `角色 · ${c.name || c.id}`, slots: [] }))
      : k === 'animation' ? [
          ...chars.map(c => ({ val: `characters/${c.id}`, label: `角色 · ${c.name || c.id}${c.model ? ' (模型)' : ''}`, slots: c.model ? [...MFAI_SLOTS, 'entry', 'link'] : MFAI_SLOTS })),
          ...mobs.filter(m => m.model).map(m => ({ val: `mobs/${m.id}`, label: `生物 · ${m.name || m.id} (模型)`, slots: MFAI_SLOTS.slice(0, 3) })),
        ] : [];
    if (!tw.hidden) {
      targetEl.innerHTML = targets.length
        ? targets.map(t => `<option value="${esc(t.val)}">${esc(t.label)}</option>`).join('')
        : `<option value="">${k === 'tree' ? '暂无现有角色' : '暂无角色或带模型生物'}</option>`;
      if (!sw.hidden) syncSlots();
    }
    invalidate();
  };
  const buildReq = () => {
    const k = kindEl.value, q = { kind: k, agent: agentEl.value, text: textEl.value.trim(), target: k === 'tree' || k === 'animation' ? targetEl.value : '', slot: k === 'animation' ? slotEl.value : '' };
    if (k === 'diagnose') q.log = logEl.value;
    return q;
  };

  kindEl.onchange = syncKind;
  targetEl.onchange = () => { if (kindEl.value === 'animation') syncSlots(); invalidate(); };
  auto.onchange=async()=>{
    const next=auto.checked?agentEl.value:'';
    if(next&&!confirm('此后本项目每次构建失败都会自动向 '+agentEl.selectedOptions[0].textContent+' 发送筛选后的日志。可能产生费用，且无法保证移除所有敏感信息。本次工作台关闭后失效。是否开启？')){
      auto.checked=false;return;
    }
    try{await api('ai_auto',{agent:next});autoAgent=next;auto.title=next;$('#mfai-auto-box').title=next?'已绑定 '+next:'';setSt(next?'自动诊断已开启':'自动诊断已关闭','ok')}
    catch(e){auto.checked=!!autoAgent;error(e)}
  };
  agentEl.onchange=()=>{invalidate();if(autoAgent&&autoAgent!==agentEl.value)setSt('自动诊断仍使用 '+autoAgent+'，关闭再开启可更换入口')};
  slotEl.onchange = textEl.oninput = logEl.oninput = invalidate;
  exEl.onclick = e => {
    const b = e.target.closest('.mfai-chip');
    if (!b || busy) return;
    textEl.value = MFAI_KINDS[kindEl.value].ex[Number(b.dataset.i)] || '';
    invalidate();
  };
  btnPrev.onclick = async () => {
    if (busy) return;
    const q = buildReq();
    if (!q.agent) return setSt('无可用 AI 引擎', 'err');
    if ((q.kind === 'tree' || q.kind === 'animation') && !q.target) return setSt('请先选择有效目标实体', 'err');
    if (q.kind === 'animation' && !q.slot) return setSt('请选择有效动作槽', 'err');
    if (q.kind === 'diagnose' ? !q.log.trim() : !q.text) return setSt(q.kind === 'diagnose' ? '请填写编译日志' : '请输入需求描述', 'err');
    invalidate();
    setBusy(true, '正在生成提示词预览…');
    try {
      const r = await api('ai_preview', q);
      if (!alive()) return;
      draft = { q, prompt: String(r?.prompt ?? '') };
      ppre.textContent = draft.prompt; pbox.hidden = false;
      setSt('预览就绪，请核对后手动确认发送', 'ok');
    } catch (e) { if (alive()) { setSt('预览失败，可重试', 'err'); error(e); } }
    finally { if (alive()) setBusy(false); }
  };
  function display(r){
    pbox.hidden = true;
    rsum.textContent = [r.summary, r.job_id].join(' · ');
    rpre.textContent = r.preview; rbox.hidden = false;
    token = r.token||''; btnApply.hidden = !token;
    setSt(token?'已校验，可应用到编辑器草稿':'已取回，请核对结果','ok');
  }
  async function resume(id){
    if(busy)return;
    invalidate();setBusy(true,'正在取回 '+id);
    try{const r=await aiWait(id,mid,s=>{if(alive())setSt(s,'run')});if(alive())display(r)}
    catch(e){if(alive()){error(e);setSt('取回失败 · '+id,'err')}}
    finally{if(alive())setBusy(false)}
  }
  async function refreshJobs(){
    const rows=await api('ai_recent');
    if(!alive())return;
    recent.innerHTML=rows.length?'<span>最近工单 · 点击取回</span>':'';
    for(const row of rows){
      const b=document.createElement('button');b.type='button';b.className='mfai-chip';
      b.textContent=MFAI_KINDS[row.kind].label+' · '+row.agent+' · '+row.job_id.slice(-6);
      b.title=row.job_id;b.onclick=()=>resume(row.job_id);recent.appendChild(b);
    }
  }
  btnRun.onclick = async () => {
    if (busy || !draft) return;
    const { q, prompt } = draft;
    invalidate();setBusy(true, '正在提交给 Foreman…');
    try {
      const r = await aiRun(q, prompt, s => { if (alive()) setSt(String(s || '处理中…'), 'run'); });
      if (!alive()) return;
      display(r);
    } catch (e) { if (alive()) { setSt('请查看任务记录后再重试', 'err'); error(e); } }
    finally { if (alive()){setBusy(false);refreshJobs().catch(error)} }
  };
  btnApply.onclick = async () => {
    if (busy || !token) return;
    setBusy(true, '正在应用到当前草稿…');
    try {
      await aiApply(token);
      if (!alive()) return;
      token = ''; btnApply.textContent = '已应用';
      setSt('已应用到当前编辑器草稿', 'ok');
    } catch (e) { if (alive()) { btnApply.textContent = '重试应用'; setSt('应用失败，可重试', 'err'); error(e); } }
    finally { if (alive()) setBusy(false); }
  };

  syncKind();
  setBusy(true, '正在加载引擎列表…');
  try {
    const info = await api('ai_info');
    if (!alive()) return;
    const agents = Array.isArray(info?.agents) ? info.agents : [];
    hasAgent = agents.length > 0;
    agentEl.innerHTML = hasAgent ? agents.map(a => `<option value="${esc(a.id)}">${esc(a.label || a.id)}</option>`).join('') : '<option value="">未配置可用引擎</option>';
    autoAgent=info.auto||'';auto.checked=!!autoAgent;
    if(agents.some(a=>a.id===autoAgent))agentEl.value=autoAgent;
    auto.disabled=!hasAgent;
    if(autoAgent)$('#mfai-auto-box').title='已绑定 '+autoAgent;
    if (info?.message) noteEl.textContent += ' ' + String(info.message);
    setSt(hasAgent ? '就绪，填写后请先预览' : '当前无可用 AI 引擎', hasAgent ? '' : 'err');
  } catch (e) { if (alive()) { agentEl.innerHTML = '<option value="">加载失败</option>'; setSt('引擎加载失败', 'err'); error(e); } }
  finally { if (alive()) setBusy(false); }
  if(alive()){await refreshJobs();if(job)await resume(job)}
}

async function aiWait(job,id,onStatus){
 for(let i=0;i<450;i++){
   if(mid!==id)throw Error('项目已切换，请回到原项目取回工单');
   onStatus('等待回复 · '+job);
   if(i)await new Promise(r=>setTimeout(r,2100));
   const result=await api('ai_status',{mid:id,job_id:job});
   if(result.status==='done')return result;
   if(!modal.open||!$('#mfai-root'))throw Error('已暂停查看，可重新打开 AI 助手取回结果');
 }
 throw Error('等待超时，请从最近工单取回结果');
}
async function aiRun(q,prompt,onStatus){
 const id=mid;
 const row=await api('ai_submit',{...q,prompt});
 return aiWait(row.job_id,id,onStatus);
}
async function aiApply(token){
 ensureSaved();
 const r=await api('ai_draft',{token});
 ensureSaved();
 if(!modal.open||!$('#mfai-root'))return;
 modal.close();
 select(r.group,r.index,r.entry,r.kind==='tree'?'talents':r.kind==='animation'?(r.group==='characters'?'poses':'model'):'edit');
 if(r.kind==='animation'&&r.group==='characters'){hero.clip=r.slot;draw()}
 if(r.kind==='animation'&&r.group==='mobs'&&$('#motion')){
  $('#motion').value=r.slot;$('#motion').dispatchEvent(new Event('change'));
 }
 toast('已载入草稿，检查后点击保存');
}
