"""Offline, new-project-only wizard. Route before Studio.folder(mid).

dispatch(studio, q): q.action is wizard_preview or wizard_create. Both take
id (NEW project ID), name, template (gem_lamp/weapon/mob), optional params.
app.js transport fields mid/rev are tolerated but never used as a destination.
Unknown fields, including path/root/directory, are rejected. ValueError is a
user validation error; OSError is a storage failure. No build or AI is started.
"""
import base64
import ctypes
import errno
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

from .schema import fields, identifier, require, validate
from .textures import paint


_DEFAULTS = {
    'gem_lamp': dict(item_name='薄荷宝石', block_name='薄荷灯', color='#78E8BD',
                     stack=64, light=15, hardness=1.5, resistance=4, recipe_count=4),
    'weapon': dict(weapon_name='薄荷长剑', color='#78E8BD', shape='sword',
                   material='iron', damage=7, speed=1.6, reach=3, durability=500),
    'mob': dict(mob_name='薄荷小牛', color='#78E8BD', species='cow',
                health=20, speed=0.2, damage=0, defense=2),
}
_GROUPS = ('items', 'blocks', 'weapons', 'armor', 'mobs')


def _label(value, at):
    require(isinstance(value, str) and value.isprintable()
            and 1 <= len(value.strip()) <= 100, f'{at} 应为 1 到 100 个可显示字符')
    return value.strip()


def _project(q):
    fields(q, 'action id name template', 'params mid rev', '向导请求')
    require(q['action'] in ('wizard_preview', 'wizard_create'), '未知向导操作')
    mid = identifier(q['id'], True)
    template = q['template']
    require(isinstance(template, str) and template in _DEFAULTS, '未知离线模板')
    defaults = _DEFAULTS[template]
    given = q.get('params', {})
    fields(given, '', ' '.join(defaults), '模板参数')
    p = {**defaults, **given}
    for key in p:
        if key.endswith('_name'):
            p[key] = _label(p[key], key)
    project = dict(id=mid, name=_label(q['name'], '项目名称'), version='1.0.0',
                   items=[], blocks=[], weapons=[], armor=[], mobs=[], recipes=[])
    color = p['color']
    if template == 'gem_lamp':
        project['items'] = [dict(id='gem', name=p['item_name'], color=color,
                                 stack=p['stack'], style='gem')]
        project['blocks'] = [dict(id='lamp', name=p['block_name'], color=color,
                                  light=p['light'], hardness=p['hardness'],
                                  resistance=p['resistance'])]
        project['recipes'] = [
            dict(id='gem', type='shapeless', ingredients=['minecraft:emerald',
                 'minecraft:amethyst_shard'], result='gem', count=1),
            dict(id='lamp', type='shaped', pattern=[' G ', 'GTG', ' G '],
                 key={'G': 'gem', 'T': 'minecraft:torch'}, result='lamp',
                 count=p['recipe_count']),
        ]
    elif template == 'weapon':
        project['weapons'] = [dict(id='blade', name=p['weapon_name'], color=color,
            **{k: p[k] for k in ('shape', 'material', 'damage', 'speed', 'reach', 'durability')})]
        ingredient = {'iron': 'iron_ingot', 'gold': 'gold_ingot',
                      'diamond': 'diamond', 'netherite': 'netherite_ingot'}
        # Validate before looking up untrusted enum values below.
        validate(project, mid)
        project['recipes'] = [dict(id='blade', type='shaped', pattern=[' M ', ' M ', ' S '],
            key={'M': 'minecraft:' + ingredient[p['material']], 'S': 'minecraft:stick'},
            result='blade', count=1)]
    else:
        project['mobs'] = [dict(id='companion', name=p['mob_name'], color=color,
            **{k: p[k] for k in ('species', 'health', 'speed', 'damage', 'defense')})]
    recipes = validate(project, mid)
    return project, recipes


def _plain(path):
    require(path.is_absolute() and path.resolve() == path, '项目路径不能包含链接或跳转')
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode)
            and not (getattr(info, 'st_file_attributes', 0) & 0x400),
            '项目路径不能使用符号链接或重解析点')
    require(stat.S_ISDIR(info.st_mode), '项目根路径必须是普通目录')
    return info


def _projects(studio):
    root, base = Path(studio.root), Path(studio.projects)
    _plain(root)
    require(base == root / 'projects', '项目只能创建在工作台的 projects 目录')
    _plain(base)
    return base


def _available(base, mid):
    # lexists also detects dangling symlinks. Case-folding keeps IDs portable
    # across Windows and case-sensitive filesystems, including old directories.
    target = base / mid
    require(not os.path.lexists(target)
            and not any(p.name.casefold() == mid.casefold() for p in base.iterdir()),
            '项目 ID 已存在，不会覆盖现有文件或目录')
    require(target.resolve() == target, '项目目标路径异常')
    return target


def _publish(stage, target):
    """Atomically publish a complete directory, with OS-level no-replace.

    os.rename on POSIX can replace an existing empty directory, so it must not
    be used there. Unsupported platforms/filesystems fail closed.
    """
    if os.name == 'nt':
        os.rename(stage, target)  # Windows always fails if target exists.
    elif sys.platform.startswith('linux'):
        libc = ctypes.CDLL(None, use_errno=True)
        rename = getattr(libc, 'renameat2', None)
        if rename is None:
            raise OSError(errno.ENOTSUP, '系统不支持原子且禁止覆盖的目录发布')
        rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                           ctypes.c_char_p, ctypes.c_uint)
        rename.restype = ctypes.c_int
        if rename(-100, os.fsencode(stage), -100, os.fsencode(target), 1):
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), str(target))
    else:
        raise OSError(errno.ENOTSUP, '系统不支持原子且禁止覆盖的目录发布')


def _create(studio, project):
    # Use the existing Studio RLock: other in-process project mutations share it.
    with studio.lock:
        base = _projects(studio)
        target = _available(base, project['id'])
        before = base.stat()
        data = (json.dumps(project, ensure_ascii=False, allow_nan=False, indent=2)
                + '\n').encode('utf-8')
        stage = Path(tempfile.mkdtemp(prefix='.wizard-', dir=base))
        try:
            with (stage / 'project.json').open('xb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            _projects(studio)
            require(os.path.samestat(before, base.stat()), '项目根目录已变化，请重试')
            _available(base, project['id'])
            try:
                _publish(stage, target)
            except FileExistsError as exc:
                raise ValueError('项目 ID 已存在，不会覆盖现有文件或目录') from exc
        finally:
            # Only our private staging file/directory; never delete the target.
            if stage.exists():
                (stage / 'project.json').unlink(missing_ok=True)
                stage.rmdir()
    return dict(id=project['id'], created=True, directory='projects/' + project['id'])


def _icons(project):
    return {x['id']: 'data:image/png;base64,' + base64.b64encode(
        paint(x, group == 'blocks')).decode('ascii')
        for group in _GROUPS for x in project[group]}


def template_icons():
    """Paint only the built-in defaults. Do not open or reserve a project."""
    return {key: list(_icons(_project(dict(action='wizard_preview', template=key,
                                          id='example', name='示例'))[0]).values())
            for key in _DEFAULTS}


def dispatch(studio, q):
    """Preview is read-only; create returns {id, created, directory}."""
    require(isinstance(q, dict), '向导请求应为对象')
    project, recipes = _project(q)
    if q['action'] == 'wizard_create':
        return _create(studio, project)
    with studio.lock:
        _available(_projects(studio), project['id'])
    icons = _icons(project)
    notes = (['生物使用现有原型。预览显示刷怪蛋图标。',
              '构建后可以在创造模式取得刷怪蛋。模板未添加合成配方和自然生成规则。']
             if q['template'] == 'mob' else
             ['预览由资源生成器绘制。灯显示方块贴图，武器显示物品图标。'])
    return dict(id=project['id'], template=q['template'], directory='projects/' + project['id'],
                project=project, icons=icons, recipes=recipes, notes=notes)
