"""Data plugin API v1. Untrusted manifests provide presets, never executable code."""
import re
import json
from pathlib import Path
from .schema import fields, number, labels, require, identifier, read, unique

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ('weapons','armor','mobs')
GEAR = ('items','blocks') + GROUPS
DEFAULTS = ('armory','outfit','bestiary')
MATERIALS = ('iron','diamond','gold','netherite')
WEAPONS = ('sword','greatsword','spear','axe','scythe')
SLOTS = ('helmet','chestplate','leggings','boots')
SPECIES = ('zombie','spider','cow')


def check_entry(group,x):
    key = identifier(x.get('id'))
    labels(x)
    required = {
        'weapons':'shape material damage speed reach durability',
        'armor':'slot material defense toughness resistance durability',
        'mobs':'species health speed damage defense'
    }
    fields(x,'id name color '+required[group],{'mobs':'en drop model','weapons':'en model skill combo arts','armor':'en'}[group],key)
    from .models import check_model, check_skill, check_combo
    if 'combo' in x:
        check_combo(x['combo'])
    if 'model' in x:
        check_model(group,x['model'])
    if 'skill' in x:
        check_skill(x['skill'])
    if 'arts' in x:
        from .arts import check_arts
        check_arts(x)
    require(isinstance(x['color'],str) and re.fullmatch('#[0-9a-fA-F]{6}',x['color']), f'{key} 颜色格式应为 #55BBAA')
    def check(k,low,high,integer=False):
        number(x[k],low,high,key+'.'+k,integer)
    if group=='mobs':
        require(x['species'] in SPECIES,f'{key} 未知生物原型')
        check('health',1,1024)
        check('speed',0.01,1)
        check('damage',0,100)
        check('defense',0,30)
        require(x['species']!='cow' or x['damage']==0,'温和生物的攻击力应为 0')
        if 'drop' in x:
            require(isinstance(x['drop'],str) and re.fullmatch(r'(?:minecraft:)?[a-z0-9_]+',x['drop']), f'{key} 掉落物 ID 无效')
    else:
        require(x['material'] in MATERIALS,f'{key} 未知材质')
        check('durability',1,100000,True)
        if group=='weapons':
            require(x['shape'] in WEAPONS,f'{key} 未知武器类型')
            check('damage',1,100)
            check('speed',0.1,8)
            check('reach',1,8)
        else:
            require(x['slot'] in SLOTS,f'{key} 未知护甲部位')
            check('defense',0,30,True)
            check('toughness',0,20)
            check('resistance',0,1)


def check_manifest(doc):
    fields(doc,'api id name version presets','description','插件')
    identifier(doc['id'],True)
    labels(doc)
    require(type(doc['api']) is int and doc['api']==1,'插件接口仅支持版本 1')
    require(isinstance(doc['version'],str) and re.fullmatch(r'[0-9]{1,5}(\.[0-9]{1,5}){2}',doc['version']),'插件版本应为 x.y.z')
    require(isinstance(doc.get('description',''),str) and len(doc.get('description',''))<=200,'插件说明最多 200 字')
    require(isinstance(doc['presets'],list) and 1<=len(doc['presets'])<=80,'插件需要 1–80 个预设')
    seen = set()
    for preset in doc['presets']:
        fields(preset,'group entry',at='预设')
        group,x=preset['group'],preset['entry']
        require(group in GROUPS and isinstance(x,dict),'不支持该预设类型')
        check_entry(group,x)
        require(x['id'] not in seen,'插件预设 ID 重复')
        seen.add(x['id'])
    return doc


def discover(root=ROOT):
    valid,errors=[],[]
    base=root/'plugins'
    for f in sorted(base.glob('*/plugin.json')):
        try:
            require(f.resolve()==f and f.stat().st_size<=262144,'仅支持本地 256 KB 内的清单')
            doc=check_manifest(read(f))
            require(doc['id']==f.parent.name,'插件目录与插件 ID 不一致')
            valid.append(doc)
        except (ValueError,OSError,TypeError,KeyError,RecursionError) as exc:
            errors.append(f'{f.parent.name} · {exc}')
    return {'list':valid,'errors':errors,'defaults':list(DEFAULTS)}


def install(root,text):
    require(isinstance(text,str) and len(text.encode())<=262144,'清单过大')
    doc=check_manifest(json.loads(text.lstrip('\ufeff'),object_pairs_hook=unique))
    folder=root/'plugins'/doc['id']
    require(folder.resolve()==folder and not folder.exists(),'插件已存在或路径异常，不会覆盖旧文件')
    data=json.dumps(doc,ensure_ascii=False,allow_nan=False,indent=2).encode()
    require(len(data)<=262144,'格式化清单超过 256 KB')
    folder.mkdir(parents=True,exist_ok=False)
    try:
        with (folder/'plugin.json').open('xb') as stream:
            stream.write(data)
    except OSError:
        if not any(folder.iterdir()):
            folder.rmdir()
        raise
    return doc['id']
