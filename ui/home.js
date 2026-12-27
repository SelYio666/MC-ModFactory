function homeView() {
  const groups = [
    ['characters', '角色', 'hero'],
    ['weapons', '武器', 'sword'],
    ['armor', '护甲', 'armor'],
    ['mobs', '生物', 'mob'],
    ['items', '物品', 'gem'],
    ['blocks', '方块', 'cube'],
    ['recipes', '配方', 'grid']
  ];
  const counts = groups.map(([k, label, icon]) => ({
    k, label, icon, n: Array.isArray(P && P[k]) ? P[k].length : 0
  }));
  const total = counts.reduce((s, g) => s + g.n, 0);
  const doc = info.doctor || {};
  const docOk = !!doc.ok;
  const docMsg = doc.msg ? esc(doc.msg) : (docOk ? '构建工具链检测通过' : '尚未通过发布前检查，建议先运行检查');

  const iso = (x, y, dx, dy, h, top, l, r, gl, gr) => {
    const p = (a) => a.map((v) => v.join(',')).join(' ');
    const g = gl ? `<polygon points="${p([[x - dx, y], [x, y + dy], [x, y + dy + 5], [x - dx, y + 5]])}" fill="${gl}"/>`
      + `<polygon points="${p([[x, y + dy], [x + dx, y], [x + dx, y + 5], [x, y + dy + 5]])}" fill="${gr}"/>` : '';
    return `<polygon points="${p([[x, y - dy], [x + dx, y], [x, y + dy], [x - dx, y]])}" fill="${top}" stroke="rgba(255,255,255,.08)" stroke-width=".6"/>`
      + `<polygon points="${p([[x - dx, y], [x, y + dy], [x, y + dy + h], [x - dx, y + h]])}" fill="${l}"/>`
      + `<polygon points="${p([[x, y + dy], [x + dx, y], [x + dx, y + h], [x, y + dy + h]])}" fill="${r}"/>${g}`;
  };
  const grass = (x, y, dx = 22, dy = 11, h = 19) => iso(x, y, dx, dy, h, '#70e1ac', '#3c332d', '#292320', '#49b586', '#2f8560');
  const stone = (x, y, dx = 22, dy = 11, h = 16) => iso(x, y, dx, dy, h, '#4a525c', '#323841', '#232830');
  const islandSvg = `<svg class="mfhome-svg" width="236" height="154" viewBox="0 0 240 156" aria-hidden="true">`
    + `<defs><radialGradient id="mfhomeGlow" cx="50%" cy="55%" r="50%"><stop offset="0%" stop-color="#70e1ac" stop-opacity=".22"/><stop offset="65%" stop-color="#f2b35e" stop-opacity=".07"/><stop offset="100%" stop-color="#121416" stop-opacity="0"/></radialGradient></defs>`
    + `<ellipse cx="120" cy="112" rx="92" ry="38" fill="url(#mfhomeGlow)"/>`
    + stone(96, 114) + stone(140, 114) + stone(118, 125, 22, 11, 18)
    + grass(118, 62) + grass(96, 73) + grass(140, 73) + grass(140, 54)
    + grass(118, 84) + grass(96, 95) + grass(140, 95) + grass(118, 106)
    + iso(96, 54, 6, 3, 19, '#8b6244', '#6d4a31', '#4d3321')
    + iso(96, 39, 20, 10, 14, '#7de6b5', '#44ab7e', '#2a7554')
    + iso(96, 28, 12, 6, 9, '#a8f5d1', '#56c292', '#358c65')
    + `<polygon points="146,61 150,92 142,96" fill="#ffd996"/><polygon points="146,61 156,90 150,92" fill="#f2b35e"/><polygon points="146,61 142,96 137,90" fill="#c27d2d"/>`
    + `<polygon points="159,75 156,93 151,93" fill="#f2b35e"/><polygon points="135,80 141,95 136,94" fill="#ffd996"/>`
    + `<polygon points="142,35 146,53 140,55" fill="#b4f8d8"/><polygon points="142,35 149,52 146,53" fill="#70e1ac"/>`
    + grass(196, 108, 14, 7, 13) + stone(42, 104, 11, 5.5, 10)
    + `<rect x="44" y="106" width="3" height="3" fill="#70e1ac"/><rect x="176" y="42" width="4" height="4" fill="#f2b35e" opacity=".85"/>`
    + `<rect x="60" y="34" width="3" height="3" fill="#70e1ac" opacity=".75"/><rect x="208" y="82" width="3" height="3" fill="#70e1ac" opacity=".6"/>`
    + `</svg>`;

  const statHtml = counts.map((g) => `<button type="button" class="mfhome-stat${g.n ? '' : ' mfhome-empty-stat'}" data-act="${g.n ? 'pick' : 'fresh'}" data-group="${g.k}"${g.n ? ' data-i="0"' : ''}>`
    + `<span class="mfhome-stat-top">${ic(g.icon)}<span>${g.label}</span></span>`
    + `<strong class="mfhome-stat-num">${g.n}</strong>`
    + `<span class="mfhome-stat-sub">${g.n ? '打开' : '新建'}</span></button>`).join('');
  const quickHtml = [...counts,{k:'food',label:'食物'}].map((g) => `<button type="button" class="mfhome-chip" data-act="fresh" data-group="${g.k}">${ic('plus')}<span>新建${g.label}</span></button>`).join('');

  main.innerHTML = `<div class="mfhome">`
    + `<div class="mfhome-hero"><div class="mfhome-hero-main">`
    + `<div class="mfhome-eyebrow"><span class="mfhome-dot"></span>MINECRAFT 1.21.1  /  NEOFORGE 21.1.268</div>`
    + `<h1 class="mfhome-title">${esc((P && P.name) || '未命名模组项目')}</h1>`
    + `<div class="mfhome-meta"><span>版本 <b>${esc((P && P.version) || '-')}</b></span><span>ID <code>${esc((P && P.id) || '-')}</code></span><span>资源总数 <b>${total}</b></span></div>`
    + `<div class="mfhome-actions"><button type="button" class="primary" data-act="test">${ic('play')}<span>构建并测试</span></button>`
    + `<button type="button" class="mfhome-btn" data-act="add">${ic('plus')}<span>快速添加</span></button>`
    + `<button type="button" class="mfhome-btn" data-act="settings">${ic('settings')}<span>项目设置</span></button></div></div>`
    + `<div class="mfhome-art">${islandSvg}</div></div>`
    + `<div class="mfhome-stats">${statHtml}</div>`
    + `<div class="mfhome-grid"><div class="mfhome-col">`
    + `<div class="mfhome-card"><div class="mfhome-head"><h2>${ic('plus')}快速制作</h2><button type="button" class="mfhome-link" data-act="add">添加资源</button></div><div class="mfhome-chips">${quickHtml}</div></div>`
    + `<div class="mfhome-card"><div class="mfhome-head"><h2>${ic('history')}最近构建</h2><button type="button" class="mfhome-link" data-act="history">全部记录</button></div><div class="mfhome-runs"><p class="mfhome-msg">正在读取构建记录…</p></div></div>`
    + `</div><div class="mfhome-col">`
    + `<div class="mfhome-card"><div class="mfhome-head"><h2>${ic('check')}构建环境</h2><span class="mfhome-badge ${docOk ? 'mfhome-ok' : 'mfhome-warn'}">${docOk ? '就绪' : '待检查'}</span></div>`
    + `<p class="mfhome-msg">${docMsg}</p><div class="mfhome-btns">`
    + `<button type="button" class="mfhome-btn" data-act="check">${ic('check')}<span>发布前检查</span></button>`
    + `<button type="button" class="mfhome-btn" data-act="env">${ic('hammer')}<span>环境配置</span></button>`
    + `<button type="button" class="mfhome-btn" data-act="backups">${ic('folder')}<span>恢复配置</span></button></div></div>`
    + `<div class="mfhome-card mfhome-ai"><div class="mfhome-head"><h2>${ic('hero')}多 AI 生产中心</h2><span class="mfhome-badge mfhome-amber">可选 · Foreman</span></div>`
    + `<p class="mfhome-msg">拆分制作工单，分配给不同 AI。独立评审通过后，再由你确认写入。</p>`
    + `<button type="button" class="mfhome-btn mfhome-ai-btn" data-act="production">${ic('flow')}<span>进入生产中心</span></button></div>`
    + `</div></div></div>`;

  const box = main.querySelector('.mfhome-runs');
  const modes = { generate: '生成', test: '测试', build: '构建' };
  Promise.resolve().then(() => api('history')).then((rows) => {
    if (!box || !box.isConnected) return;
    const list = Array.isArray(rows) ? rows.slice(0, 3) : [];
    if (!list.length) { box.innerHTML = '<p class="mfhome-msg">暂无构建记录。建议先运行发布前检查，再构建并测试。</p>'; return; }
    box.innerHTML = list.map((r) => {
      const ok = r && r.state === 'success';
      const rawRun = r && r.run != null ? String(r.run) : '';
      const mode = esc(modes[r && r.mode] || (r && r.mode) || '构建');
      const jar = r && r.jar ? `<span class="mfhome-jar" title="${esc(r.jar)}">${esc(r.jar)}</span>` : '';
      return `<div class="mfhome-run"><div class="mfhome-run-main"><span class="mfhome-badge ${ok ? 'mfhome-ok' : 'mfhome-fail'}">${ok ? '成功' : '失败'}</span>`
        + `<strong class="mfhome-run-id">${esc(rawRun || '-')}</strong><span class="mfhome-tag">${mode}</span><span class="mfhome-date">${esc((r && r.date) || '')}</span>${jar}</div>`
        + (ok && jar ? btn('verify','校验','check','mfhome-btn','data-run="'+esc(rawRun)+'"') : '')
        + `<button type="button" class="mfhome-btn mfhome-open" data-act="open" data-run="${esc(rawRun)}">${ic('folder')}<span>打开目录</span></button></div>`;
    }).join('');
  }).catch(() => { if (box && box.isConnected) box.innerHTML = '<p class="mfhome-msg">构建记录读取失败。</p>'; });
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
