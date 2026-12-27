/* Load alongside app.js. Only wizardView is exported; no project is required.
 * API: wizard_preview/wizard_create {id,name,template,params}; id is NEW, mid
 * and rev supplied by api() are merely transport context. See core/wizard.py.
 */
(() => {
  'use strict';
  const templates = {
    gem_lamp: {
      title: '宝石与灯', mark: '01', description: '一颗宝石、一盏灯，从材料到合成。',
      scope: '2 项资源 · 2 个配方',
      fields: [
        ['item_name', '宝石名称', 'text', '薄荷宝石'],
        ['block_name', '灯的名称', 'text', '薄荷灯'],
        ['color', '资源颜色', 'color', '#78e8bd'],
        ['stack', '宝石堆叠上限', 'number', 64, 1, 99, 1],
        ['light', '灯亮度', 'number', 15, 0, 15, 1],
        ['hardness', '灯硬度', 'number', 1.5, 0, 10000, 'any'],
        ['resistance', '灯爆炸抗性', 'number', 4, 0, 3600000, 'any'],
        ['recipe_count', '每次合成灯的数量', 'number', 4, 1, 64, 1]
      ]
    },
    weapon: {
      title: '第一把武器', mark: '02', description: '选择外形和材质，调整自己的战斗手感。',
      scope: '1 把武器 · 1 个配方',
      fields: [
        ['weapon_name', '武器名称', 'text', '薄荷长剑'],
        ['color', '武器颜色', 'color', '#78e8bd'],
        ['shape', '武器外形', 'select', 'sword', [['sword', '长剑'], ['greatsword', '大剑'], ['spear', '长矛'], ['axe', '斧'], ['scythe', '镰刀']]],
        ['material', '基础材质 / 合成材料', 'select', 'iron', [['iron', '铁'], ['gold', '金'], ['diamond', '钻石'], ['netherite', '下界合金']]],
        ['damage', '攻击伤害', 'number', 7, 1, 100, 'any'],
        ['speed', '攻击速度', 'number', 1.6, 0.1, 8, 'any'],
        ['reach', '攻击距离', 'number', 3, 1, 8, 'any'],
        ['durability', '耐久度', 'number', 500, 1, 100000, 1]
      ]
    },
    mob: {
      title: '生物伙伴', mark: '03', description: '从已有生物原型开始，制作配色与属性。',
      scope: '1 种生物与刷怪蛋 · 创造模式获取',
      fields: [
        ['mob_name', '生物名称', 'text', '薄荷小牛'],
        ['color', '生物颜色', 'color', '#78e8bd'],
        ['species', '生物原型', 'select', 'cow', [['cow', '牛 · 温和'], ['zombie', '僵尸 · 敌对'], ['spider', '蜘蛛']]],
        ['health', '生命值', 'number', 20, 1, 1024, 'any'],
        ['speed', '移动速度', 'number', 0.2, 0.01, 1, 'any'],
        ['damage', '攻击伤害（牛必须为 0）', 'number', 0, 0, 100, 'any'],
        ['defense', '护甲值', 'number', 2, 0, 30, 'any']
      ]
    }
  };
  const newForm = () => ({step: 0, id: 'mint_world', name: '我的薄荷模组', template: 'gem_lamp',
    params: Object.fromEntries(Object.entries(templates).map(([key, t]) =>
      [key, Object.fromEntries(t.fields.map(f => [f[0], f[3]]))]))});
  let s = newForm();
  let generation = 0, pendingCreate = null, receipt = null;
  const request = () => ({id: s.id, name: s.name, template: s.template, params: {...s.params[s.template]}});
  const groupNames = {items: '物品', blocks: '方块', weapons: '武器', armor: '护甲', mobs: '生物 / 刷怪蛋'};
  const vanilla = {'minecraft:emerald': '绿宝石', 'minecraft:amethyst_shard': '紫水晶碎片',
    'minecraft:torch': '火把', 'minecraft:stick': '木棍', 'minecraft:iron_ingot': '铁锭',
    'minecraft:gold_ingot': '金锭', 'minecraft:diamond': '钻石', 'minecraft:netherite_ingot': '下界合金锭'};

  function resources(data) {
    return Object.keys(groupNames).flatMap(g => (data.project[g] || []).map(x => ({...x, group: g})));
  }

  function previewHTML(data, full = false) {
    const rows = resources(data);
    const named = id => rows.find(x => x.id === id)?.name || vanilla[id] || id;
    const icon = id => data.icons[id] ? `<img src="${esc(data.icons[id])}" alt="">` : '';
    const assets = rows.map(x => `<div class="wiz30-resource">${icon(x.id)}<div><b>${esc(x.name)}</b>
      <span>${groupNames[x.group]}</span><code>${esc(data.id)}:${esc(x.id)}</code></div></div>`).join('');
    const recipes = data.project.recipes.map(r => {
      const grid = r.type === 'shaped' ? `<div class="wiz30-recipe-grid">${Array.from({length: 9}, (_, i) => {
        const ch = r.pattern[Math.floor(i / 3)]?.[i % 3] || ' ';
        const id = r.key[ch];
        return `<span title="${esc(id ? named(id) + ' · ' + id : '空格')}">${id ? icon(id) || esc(named(id)) : ''}</span>`;
      }).join('')}</div>` : '';
      const ingredients = r.type === 'shaped'
        ? Object.entries(r.key).map(([ch, id]) => `${named(id)} × ${r.pattern.join('').split(ch).length - 1}`).join(' + ')
        : r.ingredients.map(named).join(' + ');
      return `<div class="wiz30-recipe">${grid}<div><b>${esc(named(r.result))} × ${r.count || 1}</b>
        <small>${r.type === 'shaped' ? '工作台 · 按图摆放' : '无序合成 · 顺序不限'}</small>
        <p>${esc(ingredients)}</p></div></div>`;
    }).join('') || '<p class="wiz30-muted">此模板不生成配方。构建后在创造模式使用刷怪蛋；不会自然生成。</p>';
    return `<div class="wiz30-preview-title"><h2>${full ? '生成内容确认' : '即时资源预览'}</h2><span>实际 PNG</span></div>
      <div class="wiz30-assets">${assets}</div>
      <h3>将生成的配方</h3>${recipes}
      ${data.notes.map(n => `<p class="wiz30-note">${esc(n)}</p>`).join('')}
      ${full ? `<details><summary>查看完整项目参数 JSON</summary><pre>${esc(JSON.stringify(data.project, null, 2))}</pre></details>` : ''}`;
  }

  function guidance(id) {
    // Existing app.js delegated actions. Opening env/production does not start
    // a network build or AI run; those remain explicit actions in their views.
    const box = document.createElement('div');
    box.className = 'wiz30 wiz30-finish';
    box.innerHTML = `<div class="wiz30-panel"><span class="wiz30-eyebrow">项目已创建</span>
      <h2>${esc(id)} · 下一步，检查并构建</h2>
      <p>建议先生成源码，再检查项目。需要下载依赖时打开联网构建设置；AI 生产为可选操作，可能产生费用。</p>
      <div class="wiz30-actions"><button type="button" data-act="generate">生成源码（离线）</button>
      <button type="button" data-act="check">检查项目</button>
      <button type="button" data-act="env">联网构建设置…</button>
      <button type="button" data-act="production">打开 AI 生产…</button></div>
      <small>创建向导只保存项目，不会自动构建、联网、提交或调用 AI。</small></div>`;
    main.prepend(box);
  }

  window.wizardView = function wizardView() {
    const epoch = ++generation;
    let sequence = 0, timer = null, last = null, busy = false;
    const root = document.createElement('div');
    root.className = 'wiz30';
    main.replaceChildren(root);
    const alive = () => root.isConnected && kind === 'wizard' && epoch === generation;
    const observer = new MutationObserver(() => {
      if (!root.isConnected) {
        clearTimeout(timer);
        sequence++;
        observer.disconnect();
      }
    });
    observer.observe(main, {childList: true});
    const find = selector => root.querySelector(selector);
    let artwork = {};
    function paintCards() {
      if (!alive()) return;
      for (const card of root.querySelectorAll('[data-wiz-template]')) {
        const icons = artwork[card.dataset.wizTemplate] || [];
        card.querySelector('.wiz30-art').innerHTML = icons.map(url => sprite(url)).join('');
      }
    }
    api('wizard_icons').then(icons => { artwork = icons; paintCards(); }).catch(error);
    const message = (text, bad = false) => {
      const el = find('.wiz30-status');
      if (el) { el.textContent = text; el.classList.toggle('wiz30-error', bad); }
    };
    function controls() {
      root.querySelectorAll('button')
        .forEach(b => { b.disabled = busy || !!pendingCreate; });
      const create = find('[data-wiz-create]');
      if (create) create.disabled = busy || !!pendingCreate || !last;
      root.setAttribute('aria-busy', String(busy || !!pendingCreate));
    }
    function field(f) {
      const [key, label, type, , min, max, step] = f;
      const value = s.params[s.template][key];
      const attrs = `data-wiz-param="${key}"`;
      let input;
      if (type === 'select') {
        input = `<select ${attrs}>${min.map(([v, name]) => `<option value="${v}"${value === v ? ' selected' : ''}>${name}</option>`).join('')}</select>`;
      } else if (type === 'color') {
        input = `<span class="wiz30-color"><input type="color" ${attrs} value="${esc(value)}" aria-label="${label}">
          <input type="text" data-wiz-hex="${key}" value="${esc(value)}" pattern="#[0-9a-fA-F]{6}" maxlength="7" required aria-label="${label}十六进制值"></span>`;
      } else {
        input = `<input type="${type}" ${attrs} value="${esc(value)}" required ${type === 'number'
          ? `min="${min}" max="${max}" step="${step}"` : 'maxlength="100"'}>`;
      }
      return `<label>${label}${input}${type === 'number' ? `<small>${min}–${max}${step === 1 ? ' · 整数' : ''}</small>` : ''}</label>`;
    }
    function render() {
      sequence++;
      clearTimeout(timer);
      last = null;
      const t = templates[s.template];
      const steps = ['选一个起点', '改成你的作品', '确认并创建'];
      root.innerHTML = `<div class="wiz30-heading"><div><span class="wiz30-eyebrow">MC-MODFACTORY / 新手制作</span>
        <h1>制作你的第一个模组</h1><p>选择模板，调整参数并预览效果。创建项目支持离线操作。</p></div><span class="wiz30-badge">新建项目</span></div>
        <ol class="wiz30-steps" aria-label="制作步骤">${steps.map((text, i) => `<li${s.step === i ? ' aria-current="step"' : ''} class="${i < s.step ? 'wiz30-done' : ''}"><b>${i + 1}</b><span>${text}</span></li>`).join('')}</ol>
        <div class="wiz30-status" role="status" aria-live="polite" aria-atomic="true"></div>
        <div class="wiz30-body"></div>`;
      const body = find('.wiz30-body');
      if (receipt) {
        body.innerHTML = `<div class="wiz30-panel"><h2>项目已经创建</h2><p><code>${esc(receipt.directory)}</code></p>
          <p>可以继续进入项目。重复点击不会再次创建项目。</p><div class="wiz30-actions">
          <button type="button" data-wiz-open class="wiz30-primary">进入项目并查看构建引导</button>
          <button type="button" data-wiz-new>制作另一个项目</button></div></div>`;
      } else if (s.step === 0) {
        body.innerHTML = `<div class="wiz30-templates" role="group" aria-label="离线模板">${Object.entries(templates).map(([key, x]) =>
          `<button type="button" class="wiz30-template" data-wiz-template="${key}" aria-pressed="${key === s.template}">
            <span class="wiz30-template-mark">${x.mark}<span class="wiz30-art"></span></span><strong>${x.title}</strong><p>${x.description}</p><small>${x.scope}</small>
            <span class="wiz30-choice">${key === s.template ? '已选择' : '选择这个模板'}</span></button>`).join('')}</div>
          <p class="wiz30-note">不需要先打开项目。向导只创建全新目录，不会写入当前项目。</p>
          <div class="wiz30-actions wiz30-navigation"><span>稍后还可以返回修改选择</span><button type="button" data-wiz-next class="wiz30-primary">下一步：自定义</button></div>`;
        paintCards();
      } else if (s.step === 1) {
        body.innerHTML = `<div class="wiz30-layout"><form class="wiz30-panel" novalidate>
          <h2>给作品起个名字</h2><div class="wiz30-fields">
            <label>项目名称<input data-wiz-base="name" value="${esc(s.name)}" required maxlength="100" autocomplete="off"></label>
            <label>新项目 ID<input data-wiz-base="id" value="${esc(s.id)}" required pattern="[a-z][a-z0-9_]{1,31}" minlength="2" maxlength="32" spellcheck="false" autocomplete="off"></label>
          </div><p class="wiz30-note">ID 使用小写字母开头的 2–32 位英文、数字和下划线，不能与已有项目重名。保存位置固定为 projects/ID。</p>
          <h2>${t.title} · 自定义参数</h2><div class="wiz30-fields">${t.fields.map(field).join('')}</div>
          <p class="wiz30-note">资源 ID 由模板固定；创建后可在现有编辑器继续调整资源与配方。</p></form>
          <div class="wiz30-panel wiz30-preview" aria-label="资源与配方预览"></div></div>
          <div class="wiz30-actions wiz30-navigation"><button type="button" data-wiz-back>上一步</button><button type="button" data-wiz-next class="wiz30-primary">下一步：确认内容</button></div>`;
        schedule(0);
      } else {
        body.innerHTML = `<div class="wiz30-panel"><h2>${esc(s.name)} <span class="wiz30-badge">v1.0.0</span></h2>
          <p>新目录：<code>projects/${esc(s.id)}</code> · ${t.title}</p>
          <p class="wiz30-note">本次仅保存 project.json，贴图由内置生成器按参数生成。不会启动构建、联网或 AI。</p>
          <p class="wiz30-note">创建后进入项目：先生成源码、检查项目，再按需配置联网构建；也可打开 AI 生产中心继续制作。</p>
          <div class="wiz30-preview"></div></div><div class="wiz30-actions wiz30-navigation">
          <button type="button" data-wiz-back>上一步：继续修改</button><button type="button" data-wiz-create class="wiz30-primary" disabled>创建全新项目</button></div>`;
        schedule(0);
      }
      controls();
      if (pendingCreate) message('正在创建，请稍候。即使离开页面，服务器仍可能完成创建。');
    }
    function localValidation(report = false) {
      const form = find('form');
      if (form && !(report ? form.reportValidity() : form.checkValidity())) return false;
      return true;
    }
    async function preview(report = false) {
      clearTimeout(timer);
      const seq = ++sequence, payload = request(), signature = JSON.stringify(payload);
      last = null;
      controls();
      const panel = find('.wiz30-preview');
      if (!localValidation(report)) {
        message('请填写有效的名称、ID 和参数；数值范围显示在输入框下方。', true);
        if (panel) panel.innerHTML = '<p class="wiz30-muted">修正参数后将自动更新真实图标与配方。</p>';
        return null;
      }
      message('正在本机校验并生成预览…');
      if (panel) panel.setAttribute('aria-busy', 'true');
      try {
        const data = await api('wizard_preview', payload);
        if (!alive() || seq !== sequence || signature !== JSON.stringify(request())) return null;
        last = data;
        if (panel) panel.innerHTML = previewHTML(data, s.step === 2);
        message('校验通过 · ' + data.directory + ' · 创建时会再次检查是否重名');
        return data;
      } catch (e) {
        if (alive() && seq === sequence) {
          message(e.message || String(e), true);
          if (panel) panel.innerHTML = '<p class="wiz30-muted">预览未通过校验，请修改参数后重试。</p>';
        }
        return null;
      } finally {
        if (alive() && seq === sequence) {
          if (panel) panel.removeAttribute('aria-busy');
          controls();
        }
      }
    }
    function schedule(delay = 220) {
      clearTimeout(timer);
      sequence++; // Invalidate old responses immediately, before the debounce.
      last = null;
      controls();
      const panel = find('.wiz30-preview');
      if (panel) panel.innerHTML = '<p class="wiz30-muted">参数已更新，正在准备预览…</p>';
      timer = setTimeout(() => { if (alive()) void preview(); }, delay);
    }
    async function openCreated() {
      if (!receipt || busy || pendingCreate) return;
      const id = receipt.id;
      busy = true;
      controls();
      message('项目已保存，正在刷新项目列表…');
      try {
        await overview();
        if (!alive()) return;
        await load(id);
        if (epoch === generation && mid === id && kind === 'home') {
            receipt = null;
            s = newForm();s.id = '';
            guidance(id);
          }
      } catch (e) {
        if (alive()) message(`项目 ${id} 已创建，但打开失败：${e.message || e}。可点击“进入项目”重试。`, true);
        else toast(`项目 ${id} 已创建，可从项目列表打开。`, true);
      } finally {
        busy = false;
        if (alive()) controls();
      }
    }
    async function create() {
      if (busy || pendingCreate || !last || s.step !== 2) return;
      busy = true;
      controls();
      const payload = request();
      message('正在创建全新项目…');
      pendingCreate = api('wizard_create', payload);
      try {
        receipt = await pendingCreate;
      } catch (e) {
        if (alive()) message(`创建未确认：${e.message || e}。若连接中断，请先检查项目列表；不要换 ID 反复创建。`, true);
        else toast('创建结果未确认，请检查项目列表。', true);
      } finally {
        pendingCreate = null;
        busy = false;
        if (alive()) controls();
      }
      if (!receipt) return;
      if (!alive()) { toast(`项目 ${receipt.id} 已创建，可从项目列表或向导打开。`); return; }
      render();
      await openCreated();
    }
    root.addEventListener('submit', e => e.preventDefault());
    root.addEventListener('input', e => {
      const el = e.target;
      // Edits during a Next-step validation must still invalidate that request.
      if (pendingCreate) return;
      if (el.dataset.wizBase) s[el.dataset.wizBase] = el.value;
      else if (el.dataset.wizParam || el.dataset.wizHex) {
        const key = el.dataset.wizParam || el.dataset.wizHex;
        s.params[s.template][key] = el.type === 'number' ? (el.value === '' ? null : Number(el.value)) : el.value;
        if (key === 'color') {
          const hex = find('[data-wiz-hex]'), picker = find('input[type="color"]');
          if (el === picker) hex.value = el.value;
          else if (/^#[0-9a-f]{6}$/i.test(el.value)) picker.value = el.value;
        }
        if (key === 'species' && el.value === 'cow') {
          s.params.mob.damage = 0;
          find('[data-wiz-param="damage"]').value = '0';
        }
      } else return;
      schedule();
    });
    root.addEventListener('click', async e => {
      const button = e.target.closest('button');
      if (!button || !root.contains(button) || button.disabled || busy || pendingCreate) return;
      try {
        if (button.dataset.wizTemplate) {
          s.template = button.dataset.wizTemplate;
          render();
          find(`[data-wiz-template="${s.template}"]`).focus();
        } else if (button.hasAttribute('data-wiz-back')) {
          s.step = Math.max(0, s.step - 1); render();
        } else if (button.hasAttribute('data-wiz-next')) {
          if (s.step === 1) {
            busy = true; controls();
            const result = await preview(true);
            busy = false;
            if (!alive()) return;
            controls();
            if (!result) return;
          }
          s.step = Math.min(2, s.step + 1); render();
        } else if (button.hasAttribute('data-wiz-create')) await create();
        else if (button.hasAttribute('data-wiz-open')) await openCreated();
        else if (button.hasAttribute('data-wiz-new')) {
          receipt = null; s = newForm(); s.id = ''; render();
        }
      } catch (err) {
        busy = false;
        if (alive()) { message(err.message || String(err), true); controls(); }
      }
    });
    render();
    // A second mount during creation must not allow another submission. Show
    // the saved receipt once the request from the previous mount settles.
    if (pendingCreate) pendingCreate.then(() => {
      if (alive()) render();
    }, () => {
      if (alive()) { render(); message('创建结果未确认，请先检查项目列表。', true); }
    });
  };
})();
