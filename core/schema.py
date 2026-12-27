"""Project validation and translation to the Minecraft 1.21.1 recipe format."""
import json
import math
import re
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1]/'.local'/'items-1.21.1.txt'


def vanilla_items():
    if CATALOG.is_file():
        return set(CATALOG.read_text('ascii').split()) - {'air'}
    return None



DEVICES = re.compile(r'con|prn|aux|nul|(?:com|lpt)[0-9]')
COOK = {'smelting', 'blasting', 'smoking', 'campfire_cooking'}


def require(test, message):
    if not test:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, v in pairs:
        require(key not in result, f'JSON 字段重复 {key}')
        result[key] = v
    return result


def read(path):
    return json.loads(path.read_text('utf-8-sig'), object_pairs_hook=unique)


def identifier(s, mod=False):
    pat = r'[a-z][a-z0-9_]{1,31}' if mod else r'[a-z][a-z0-9_]{0,47}'
    require(isinstance(s, str) and re.fullmatch(pat, s) and not DEVICES.fullmatch(s),
            f'无效的 ID {s!r}，请使用小写字母开头的英文、数字和下划线')
    if mod:
        require(s not in ('minecraft', 'neoforge', 'forge', 'fml', 'java', 'c', 'fabric'), f'保留的模组 ID {s}')
    return s


def fields(obj, mandatory, optional='', at='project'):
    require(isinstance(obj, dict), f'{at} 应为对象')
    missing = set(mandatory.split()) - obj.keys()
    extra = obj.keys() - set((mandatory + ' ' + optional).split())
    require(not missing, f'{at} 缺少字段 {sorted(missing)}')
    require(not extra, f'{at} 有未知字段 {sorted(extra)}')


def labels(obj):
    for k in ('name', 'en', 'license'):
        if k in obj:
            v = obj[k]
            require(isinstance(v, str) and 0 < len(v.strip()) <= 100 and v.isprintable(),
                    f'{obj["id"]}.{k} 应为 1 到 100 个可显示字符')


def number(x, lo, hi, at, integer=True):
    ok = type(x) is int or (not integer and type(x) is float and math.isfinite(x))
    require(ok and lo <= x <= hi, f'{at} 范围 {lo}..{hi}' + ('，仅限整数' if integer else ''))
    return x


def recipe(r, mid, stacks, known):
    rid = identifier(r.get('id'))
    kind = r.get('type')
    require(isinstance(kind, str) and kind in COOK | {'shaped', 'shapeless'}, f'{rid} 未知配方类型 {kind}')
    base = 'id type result '
    out = {}

    def ingredient(s):
        require(isinstance(s, str), f'{rid} 材料必须是物品 ID')
        if s.startswith('minecraft:'):
            require(re.fullmatch('[a-z0-9_]+', s[10:]) and s[10:] != 'air' and (known is None or s[10:] in known), f'{rid} 找不到原版物品 {s}')
            return {'item': s}
        key = s.removeprefix(mid + ':')
        require(key in stacks, f'{rid} 找不到本项目物品 {s}')
        return {'item': mid + ':' + key}

    if kind in COOK:
        fields(r, base + 'ingredient', 'time xp count', rid)
        out.update(type='minecraft:' + kind, ingredient=ingredient(r['ingredient']),
                   cookingtime=number(r.get('time', 200), 1, 72000, rid+'.time'),
                   experience=number(r.get('xp', 0), 0, 1000, rid+'.xp', False))
    elif kind == 'shapeless':
        fields(r, base + 'ingredients', 'count', rid)
        items = r['ingredients']
        require(isinstance(items, list) and 1 <= len(items) <= 9, f'{rid} 需要 1 到 9 份材料')
        out.update(type='minecraft:crafting_shapeless', ingredients=[ingredient(i) for i in items])
    else:
        fields(r, base + 'pattern key', 'count', rid)
        rows, keys = r['pattern'], r['key']
        require(isinstance(rows, list) and 1 <= len(rows) <= 3 and
                all(isinstance(s, str) and re.fullmatch(r'[ -~]{1,3}', s) for s in rows) and
                len(set(map(len, rows))) == 1, f'{rid} 合成图案必须等宽且不超过 3×3')
        chars = set(''.join(rows)) - {' '}
        require(chars and isinstance(keys, dict) and chars == keys.keys(), f'{rid} 图案字符和 key 不匹配')
        out.update(type='minecraft:crafting_shaped', pattern=rows,
                   key={k: ingredient(v) for k, v in keys.items()})
    result = r['result']
    require(isinstance(result, str) and result.removeprefix(mid + ':') in stacks, f'{rid} 产物必须是本项目的物品、方块、武器、护甲或刷怪蛋')
    limit = 1 if kind in COOK else stacks[result.removeprefix(mid + ':')]
    out['result'] = {'id': ingredient(result)['item'], 'count': number(r.get('count', 1), 1, limit, rid+'.count')}
    return out


def validate(project, mid):
    identifier(mid, True)
    from .extensions import check_entry, GROUPS, GEAR
    fields(project, 'id name version items blocks recipes', 'en license weapons armor mobs plugins characters')
    enabled=project.get('plugins',[])
    require(isinstance(enabled,list) and all(identifier(x,True) for x in enabled)
            and len(enabled)==len(set(enabled)), '启用的插件 ID 有误或重复')
    require(project['id'] == mid, '目录名与模组 ID 不一致')
    labels(project)
    v = project['version']
    require(isinstance(v, str) and re.fullmatch(r'[0-9]{1,6}(\.[0-9]{1,6}){2}', v), '版本示例 1.0.0')
    known = vanilla_items()
    stacks = {}
    cooked = {}
    for group in (*GEAR,'recipes'):
        entries = project.get(group,[])
        require(isinstance(entries, list), f'{group} 应为数组')
        for i, entry in enumerate(entries):
            require(isinstance(entry, dict), f'{group}[{i}] 应为对象')
            key = identifier(entry.get('id'))
            if group == 'recipes':
                require(key not in cooked, f'配方 ID 重复 {key}')
                cooked[key] = recipe(entry, mid, stacks, known)
                continue
            if group in GROUPS:
                check_entry(group,entry)
                require(key not in stacks,f'物品、装备或刷怪蛋 ID 重复 {key}')
                stacks[key]=64 if group=='mobs' else 1
                continue
            block = group == 'blocks'
            fields(entry, 'id name', 'en color ' + ('hardness resistance light' if block else 'stack food style'), key)
            labels(entry)
            require(key not in stacks, f'物品或方块 ID 重复 {key}')
            stacks[key] = number(entry.get('stack', 64), 1, 99, key+'.stack')
            color = entry.get('color', '#52B7A4')
            require(isinstance(color, str) and re.fullmatch('#[0-9A-Fa-f]{6}', color), f'{key} 颜色示例 #37C9A1')
            if block:
                number(entry.get('hardness', 1.5), 0, 10000, key+'.hardness', False)
                number(entry.get('resistance', 4), 0, 3600000, key+'.resistance', False)
                number(entry.get('light', 0), 0, 15, key+'.light')
            else:
                require(entry.get('style', 'gem') in ('gem', 'candy', 'ingot'), f'{key} 未知的图标样式')
                if 'food' in entry:
                    food = entry['food']
                    fields(food, 'nutrition saturation', at=key+'.food')
                    number(food['nutrition'], 1, 20, key+'.nutrition')
                    number(food['saturation'], 0, 10, key+'.saturation', False)
    drops = stacks.keys() - {m['id'] for m in project.get('mobs',[])}
    for mob in project.get('mobs',[]):
        drop=mob.get('drop')
        if drop:
            if drop.startswith('minecraft:'):
                require(drop!='minecraft:air' and (known is None or drop[10:] in known),f'无效的掉落物 {drop}')
            else:
                require(drop in drops, f'找不到掉落物或选择了刷怪蛋 {drop}')
    require(stacks, '至少需要一种可注册资源')
    from .roles import check_roles
    check_roles(project)
    return cooked
