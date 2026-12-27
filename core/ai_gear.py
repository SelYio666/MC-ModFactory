"""Restricted gear generation. Keep icons, Java and asset paths under local control."""
from copy import deepcopy
from .extensions import check_entry
from .schema import fields, require

SPECS = {
    'weapon': ('武器。shape 选 sword/greatsword/spear/axe/scythe，material 选 iron/diamond/gold/netherite。'
               'damage 1..100，speed 0.1..8，reach 1..8，durability 整数1..100000。可选右键技能 skill，'
               'type 为 sweep/pulse/heal，power 0.5..100，cooldown 整数1..1200刻，cost 耐久整数0..100。'
               '非 heal 必须有 radius 1..12，仅 sweep 必须有 angle 整数10..180。格式示例\n'
               '{"id":"jade_arc","name":"碧弧","color":"#45DAB3","shape":"sword","material":"iron",'
               '"damage":8,"speed":1.6,"reach":3,"durability":800,"skill":{"type":"sweep","power":6,'
               '"cooldown":40,"cost":1,"radius":4,"angle":90}}'),
    'mob': ('生物。species 选 zombie/spider/cow。health 1..1024，speed 0.01..1，damage 0..100，'
            'cow 的 damage 必须为 0，defense 0..30。格式示例\n'
            '{"id":"fog_walker","name":"雾行者","color":"#719BCD","species":"zombie",'
            '"health":35,"speed":0.25,"damage":4,"defense":3}')
}


def gear_spec(kind):
    return '设计一个'+SPECS[kind]+'\n使用新的 id 和名称，color 为 #RRGGBB，禁止增加字段。'


def gear_entry(kind,data):
    require(kind in SPECS,'未知资源类型')
    keys='shape material damage speed reach durability skill' if kind=='weapon' else 'species health speed damage defense'
    fields(data,'id name color',keys,at='AI 资源')
    defaults=(dict(shape='sword',material='iron',damage=7,speed=1.6,reach=3,durability=500)
              if kind=='weapon' else dict(species='zombie',health=20,speed=.22,damage=0 if data.get('species')=='cow' else 3,defense=0))
    entry=defaults|deepcopy(data)
    check_entry('weapons' if kind=='weapon' else 'mobs',entry)
    return entry
