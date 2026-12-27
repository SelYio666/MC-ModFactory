"""Playable characters with optional custom rigs, combat profiles, talents and HUDs."""
import re
from .arts import encode
from .models import check_keys
from .pixels import png, shade
from .schema import fields, number, require, identifier
from .uv import decode

BONES=('head','body','right_arm','left_arm','right_leg','left_leg')
POSES=('idle','walk','attack','dodge','charge','ultimate')
EFFECTS={'power':40,'guard':30,'heal':10,'energy':20,'dodge':1,'charge':1,'ultimate':1}


def valid_text(s,limit):
    return isinstance(s,str) and s.isprintable() and 1<=len(s.strip())<=limit


def source(role):
    data={k:v for k,v in role.items() if k not in ('skin','model','mesh')}
    if 'model' in role:
        data['lengths']={k:v['length'] for k,v in role['model']['clips'].items()}
    return encode(data)


def skin(role):
    if 'skin' in role:
        data=decode(role['skin'])
        require(data[16:24]==bytes.fromhex('0000004000000040'),'角色皮肤必须为 64 × 64 PNG')
        return data
    # Six independent UV islands. The optional jacket, sleeves and hat stay transparent.
    accent=bytes.fromhex(role['color'][1:])
    hair=bytes.fromhex(role['hair'][1:])
    cloth=bytes.fromhex('273348')
    face=bytes.fromhex('EDB384')
    def pixel(x,y):
        if y<16 and x<32:
            if 8<=x<16 and 8<=y<16:
                i,j=x-8,y-8
                if j<=1 or (i in (0,1,7) and j<4) or (i==2 and j==2):
                    return shade(hair,.18 if j==1 else 0)
                if i in (1,5) and j in (4,5):
                    return shade(accent if j==5 else cloth,-.18)
                if i in (2,6) and j==4:return shade(face,.9)
                if j==6 and i in (3,4):return shade(face,-.28)
                return shade(face,-.1 if j==7 else 0)
            return shade(hair,.14 if (x+2*y)%7==0 else -.08)
        if 16<=y<32 and 16<=x<40:
            j=y-20
            if j in (0,1,8):return shade(accent,.2 if j==0 else -.12)
            if x in (23,24) and 2<=j<=7:return shade(accent,.4)
            if j==9:return shade(cloth,-.55)
            if 22<=x<=25 and j in (7,8):return shade(bytes.fromhex('F2BC59'),.12)
            return shade(cloth,.12 if x%5==0 else 0)
        arm=(40<=x<56 and 16<=y<32) or (32<=x<48 and 48<=y<64)
        leg=(x<16 and 16<=y<32) or (16<=x<32 and 48<=y<64)
        if arm or leg:
            j=(y-4)%16
            if arm and j in (0,1,2,8) or leg and j==8:return shade(accent,.2 if j==1 else -.15)
            if arm and 5<=j<8:return shade(face,0)
            return shade(cloth,-.42 if j in (9,10,11) else .08)
        return bytes(4)
    return png(64,64,pixel)


def check_role(r):
    fields(r,'id name color hair power guard switchTicks startPoints killsPerPoint tree hud poses','skin model battle mesh',at='角色')
    if 'mesh' in r:
        require(isinstance(r['mesh'], str) and re.fullmatch('[a-f0-9]{64}', r['mesh']), '转换模型的摘要无效')
    if 'model' in r:
        from .models import check_model
        check_model('characters',r['model'])
    if 'battle' in r:
        b=r['battle']
        fields(b,'capacity start regen gain window trigger entry link cooldownPct',at='独立战斗')
        number(b['cooldownPct'],50,200,'武器冷却倍率')
        number(b['capacity'],1,999,'能量上限')
        number(b['start'],0,b['capacity'],'初始能量')
        for k in ('regen','gain'):number(b[k],0,100,'回能')
        number(b['window'],5,200,'连携窗口')
        require(b['trigger'] in ('hit','kill','perfect'),'未知连携条件')
        for k in ('entry','link'):
            s=b[k]
            fields(s,'enabled name cost power radius cooldown delay particle',at='换人战技')
            require(type(s['enabled']) is bool and valid_text(s['name'],18),'战技开关或名称无效')
            number(s['power'],1,100,'战技伤害')
            number(s['radius'],1,12,'战技半径')
            number(s['cost'],0,b['capacity'],'战技能耗')
            number(s['cooldown'],5,2400,'战技冷却')
            number(s['delay'],0,40,'命中延迟')
            require(s['particle'] in ('spark','flame','soul','crit'),'未知战技粒子')
    identifier(r['id'])
    require(valid_text(r['name'],24),'角色名需 1–24 字')
    number(r['power'],0,50,'基础增伤百分比')
    number(r['guard'],0,40,'基础减伤百分比')
    number(r['switchTicks'],5,600,'切换冷却')
    number(r['startPoints'],0,99,'初始技能点')
    number(r['killsPerPoint'],1,100,'获得一点所需击杀数')
    h=r['hud']
    fields(h,'anchor x y width alpha color enabled health energy points cooldown',at='战斗 HUD')
    require(h['anchor'] in ('tl','tr','bl','br'),'HUD 锚点错误')
    for name,low,high in [('x',0,400),('y',0,400),('width',120,300),('alpha',0,100)]:
        number(h[name],low,high,'HUD '+name)
    for k in ('enabled','health','energy','points','cooldown'):
        require(type(h[k]) is bool,'HUD 开关应为布尔值')
    for color in (r['color'],r['hair'],h['color']):
        require(isinstance(color,str) and re.fullmatch('#[a-fA-F0-9]{6}',color),'颜色应为 #RRGGBB')
    if 'skin' in r:
        skin(r)
    require(isinstance(r['tree'],list) and len(r['tree'])<=8,'技能树最多 8 个节点')
    seen=set()
    gates=set()
    for n in r['tree']:
        fields(n,'id name parent cost effect value',at='技能树节点')
        key=identifier(n['id'])
        require(key not in seen and valid_text(n['name'],18),'技能 ID 重复或名称无效')
        require(isinstance(n['parent'],str) and (not n['parent'] or n['parent'] in seen),'前置节点必须存在并排在当前节点之前')
        number(n['cost'],1,20,'学习消耗')
        k=n['effect']
        require(isinstance(k,str) and k in EFFECTS,'未知技能树效果')
        number(n['value'],1,EFFECTS[k],'技能效果')
        if k in ('dodge','charge','ultimate'):
            require(k not in gates,'同一战技只能绑定一个解锁节点')
            gates.add(k)
        seen.add(key)
    fields(r['poses'],' '.join(POSES),at='全身动作')
    for name,clip in r['poses'].items():
        fields(clip,'length tracks',at=name)
        length=number(clip['length'],2,120,'动作时长')
        t=clip['tracks']
        require(isinstance(t,dict) and t.keys()<=set(BONES),'动作引用了未知玩家骨骼')
        for part,keys in t.items():
            check_keys(keys,length,-180,180,part)
            require(len(keys)<=16,'每根玩家骨骼每个动作最多 16 帧')
    require(len(source(r))<=60000,'角色数据过大，请减少关键帧或数值精度')


def check_roles(project):
    rows=project.get('characters',[])
    require(isinstance(rows,list) and len(rows)<=8,'最多 8 名可切换角色')
    registered=set()
    for r in rows:
        check_role(r)
        require(r['id'] not in registered,'角色 ID 重复')
        registered.add(r['id'])
        for n in r['tree']:
            k=n['effect']
            if k in ('dodge','charge','ultimate'):
                require(any(k in w.get('arts',{}) for w in project.get('weapons',[])),'项目中没有绑定该战技的武器 '+k)
