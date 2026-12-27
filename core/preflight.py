from __future__ import annotations

_ARRAYS = ('items', 'blocks', 'mobs', 'armor', 'weapons', 'recipes', 'characters')
_ARTS = ('ultimate', 'dodge', 'charge')

def _rows(p, key):
    v = p.get(key)
    return v if isinstance(v, list) else []

def _txt(row, key):
    v = row.get(key) if isinstance(row, dict) else None
    return v.strip() if isinstance(v, str) else ''

def _label(row):
    return _txt(row, 'id') or _txt(row, 'name') or '未命名'

def _battle(row):
    v = row.get('battle') if isinstance(row, dict) else None
    return v if isinstance(v, dict) else {}

def _linked(row):
    v = _battle(row).get('link')
    return isinstance(v, dict) and v.get('enabled') is True

def inspect_project(p, doctor):
    """Called only after render has validated schema, assets and atlas paths."""
    p = p if isinstance(p, dict) else {}
    out = []
    def add(level, title, detail): out.append({'level': level, 'title': title, 'detail': detail})

    ready = isinstance(doctor, dict) and doctor.get('ok') is True
    msg = doctor.get('msg', '') if isinstance(doctor, dict) else ''
    add('ok' if ready else 'error', '构建环境', f'{msg}。首次构建仍可能需要下载依赖。' if ready else f'JDK21/Gradle 未就绪：{msg or "原因未知"}，请先修复工具链后再构建。')

    counts = {k: len(_rows(p, k)) for k in _ARRAYS}
    labels = ('物品','方块','生物','护甲','武器','配方','角色')
    parts = '、'.join(f'{label} {n}' for label, n in zip(labels, counts.values()) if n)
    add('ok' if parts else 'warn', '资源总量', f'共 {sum(counts.values())} 项：{parts}。' if parts else '工程内没有任何资源，请确认是否遗漏。')

    add('ok', '物品与方块贴图', '已检查生成模型直接引用的本地 PNG 与图集路径。')
    lic = _txt(p, 'license')
    add('ok' if lic else 'warn', '许可字段', f'已声明许可：{lic}。' if lic else '尚未明确许可，请在项目设置中确认。')

    chars, weapons = _rows(p, 'characters'), _rows(p, 'weapons')
    arts = [(k, a['cost']) for w in weapons if isinstance(w, dict) and isinstance(w.get('arts'), dict) for k in _ARTS if isinstance(a := w['arts'].get(k), dict) and isinstance(a.get('cost'), int)]
    if not chars:
        return out
    notes = []
    for c in chars:
        b, name = _battle(c), _label(c)
        if not b:
            continue
        if b['trigger'] == 'perfect' and not any(k == 'dodge' for k, _ in arts):
            notes.append(f'{name} 需要完美闪避，但没有武器提供闪避')
        for move in ('entry', 'link'):
            if b[move]['enabled'] and b[move]['cost'] > b['capacity']:
                notes.append(f"{name} 的 {b[move]['name']} 超过能量上限")
        high = {k for k, cost in arts if cost > b['capacity']}
        if high:
            notes.append(f"{name} 的能量上限不足以使用部分战技（{', '.join(sorted(high))}）")
    if any(_battle(c) for c in chars):
        add('warn' if notes else 'ok', '角色战技', '。'.join(notes) or '角色能量上限与战技消耗相符。')

    if any(_linked(c) for c in chars):
        pairs = [(chars[i-1], c) for i, c in enumerate(chars) if _linked(c)]
        bad = [_label(c) for prev, c in pairs if not _battle(prev) or len(chars)<2]
        if bad:
            add('warn','换人连携','以下角色缺少可开启连携的前一位队友，无法触发连携技。' + '、'.join(bad))
        else:
            add('ok','换人连携','、'.join(f'{_label(a)} → {_label(b)}' for a,b in pairs))

    models = [c for c in chars if c.get('model')]
    missing = [_label(c) for c in models if not any(b['id']=='grip' for b in c['model']['bones'])]
    if models:
        add('warn' if missing else 'ok', '模型握点',
            '、'.join(missing)+' 缺少 grip 骨骼，自定义模型无法显示手持物品。' if missing else '自定义模型已设置 grip 握点。')

    tbad = []
    for c in chars:
        sp = c.get('startPoints') if isinstance(c, dict) else 0; sp = sp if isinstance(sp, int) else 0
        tree = c.get('tree') if isinstance(c, dict) else None
        nodes = [n for n in tree if isinstance(n, dict)] if isinstance(tree, list) else []
        roots = [n['cost'] for n in nodes if not _txt(n, 'parent') and isinstance(n.get('cost'), int)]
        if not roots: tbad.append(f'{_label(c)} 没有起始技能')
        elif min(roots) > sp: tbad.append(f'{_label(c)} 初始点数 {sp} 无法学习任何根节点（最低消耗 {min(roots)}），可通过击杀获得点数')
    add('warn' if tbad else 'ok', '天赋树', ('；'.join(tbad) + '。') if tbad else '全部角色均可用初始点数学习至少一项天赋节点。')

    return out
