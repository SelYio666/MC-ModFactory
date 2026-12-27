"""Validate data-only, ordered combat rules before Java generation."""
import base64
import json
from .models import check_combo, check_skill
from .schema import fields, number, require


def encode(data):
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
    return base64.b64encode(raw).decode('ascii')


def check_fx(f):
    fields(f,'shape particle count',at='技能特效')
    require(f['shape'] in ('arc','ring','helix'),'未知特效形状')
    require(f['particle'] in ('flame','soul','snow','spark','rod'),'未知粒子')
    number(f['count'],4,48,'单次粒子数')


def check_arts(weapon):
    require('combo' in weapon and 'skill' in weapon,'战技需要地面连招和基础技能')
    a=weapon['arts']
    fields(a,'capacity start gain regen cost fx branches','air persist dodge charge ultimate',at='战技')
    cap=number(a['capacity'],1,999,'能量上限')
    for k in ('start','gain','regen','cost'):
        number(a[k],0,cap,'能量 '+k)
    check_fx(a['fx'])
    if 'air' in a:
        check_combo(a['air'])
    rules=a['branches']
    require(isinstance(rules,list) and len(rules)<=6,'最多 6 条分支')
    seen=set()
    for b in rules:
        fields(b,'name trigger value cost skill fx',at='分支')
        require(isinstance(b['name'],str) and b['name'].isprintable() and 1<=len(b['name'].strip())<=24,'分支名称需 1–24 字')
        trigger=b['trigger']
        limits={'sneak':0,'airborne':0,'charged':cap,'after':len(weapon['combo']['steps']),
                'aerial':len(a.get('air',{}).get('steps',[]))}
        require(isinstance(trigger,str) and trigger in limits,'未知分支条件')
        if trigger=='aerial':
            require('air' in a,'空连分支需要空中连招')
        hi=limits[trigger]
        value=number(b['value'],int(hi>0),hi,'分支触发值')
        require((trigger,value) not in seen and not (trigger=='aerial' and ('airborne',0) in seen),
                '此条件已被前面的分支覆盖，请调整顺序')
        if trigger=='charged':
            require(all(t!='charged' or v>value for t,v in seen),'能量阈值请从高到低排列')
        seen.add((trigger,value))
        number(b['cost'],0,cap,'分支能耗')
        check_skill(b['skill'],branch=True)
        check_fx(b['fx'])
    require(type(a.get('persist',True)) is bool,'能量持久化必须为布尔值')
    for key in ('dodge','charge','ultimate'):
        if key not in a:
            continue
        action=a[key]
        specific={'dodge':'cooldown speed frames perfect refund','charge':'min full boost skill',
                  'ultimate':'recovery buff duration skill'}
        fields(action,'name cost fx '+specific[key],at=key)
        label=action['name']
        require(isinstance(label,str) and label.isprintable() and 1<=len(label.strip())<=24,'战技名称需 1–24 字')
        number(action['cost'],0,cap,'战技能耗')
        check_fx(action['fx'])
        if key=='dodge':
            frames=number(action['frames'],1,16,'闪避保护时间')
            number(action['perfect'],0,frames,'完美闪避窗口')
            number(action['cooldown'],max(5,frames+1),600,'闪避冷却')
            number(action['speed'],.1,1.6,'闪避速度',False)
            number(action['refund'],0,cap,'完美闪避回复')
        else:
            skill=action['skill']
            check_skill(skill)
            if key=='charge':
                require(skill['type']!='heal','蓄力攻击需为横扫或震荡')
                minimum=number(action['min'],1,99,'起蓄时间')
                number(action['full'],minimum+1,100,'满蓄时间')
                number(action['boost'],1,5,'满蓄倍率',False)
            else:
                number(action['recovery'],skill['cooldown'],12000,'大招独立冷却')
                require(action['buff'] in ('none','strength','speed','resistance'),'未知大招增益')
                number(action['duration'],1,1200,'增益时间')
    require(len(encode(a))<=60000,'战技数据过大，请减少关键帧或数值精度')
