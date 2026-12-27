"""Model and skill data shared by the editor, plugins and NeoForge generator."""
import re
from .schema import fields, identifier, number, require
from .pixels import png
from .uv import decode, validate_faces
from .sheets import check_layers

STATES = ('idle', 'walk', 'attack')


def vector(v, low, high, name, integer=False):
    require(isinstance(v, list) and len(v) == 3, name+' 应有 XYZ 三个值')
    for value in v:
        number(value, low, high, name, integer)


def boxes(values, colors, textured, weapon=False):
    require(isinstance(values, list) and len(values) <= 64, '每组最多 64 个方块')
    for box in values:
        fields(box, 'at size color', 'faces', at='方块')
        require(('faces' in box)==bool(textured),'原贴图与逐面 UV 需要同时提供')
        if textured:
            validate_faces(box['faces'],textured)
        vector(box['at'], -64, 64, '方块位置')
        vector(box['size'], 0.01, 16, '方块尺寸')
        if weapon:
            for a, n, offset in zip(box['at'], box['size'], (8,16,8)):
                require(-16 <= a+offset and a+offset+n <= 32, '武器方块超出物品模型边界')
        c = box['color']
        require(isinstance(c,str) and re.fullmatch('#[0-9a-fA-F]{6}', c), '模型颜色应为 #RRGGBB')
        colors.add(c.upper())
        require(len(colors) <= 16, '一个模型最多可用 16 种颜色')


def check_model(group, model):
    require(isinstance(model,dict),'模型应为对象')
    count=check_layers(model)
    colors = set()
    if group == 'weapons':
        fields(model, 'boxes', 'sheet sheets', at='武器模型')
        boxes(model['boxes'], colors, count, True)
        require(colors, '武器模型需要方块')
        return
    require(group in ('mobs','characters'), '当前资源不支持骨骼模型')
    fields(model, 'bones clips', 'sheet sheets', at='骨骼模型')
    bones = model['bones']
    require(isinstance(bones,list) and 1 <= len(bones) <= 32, '需要 1 到 32 根骨骼')
    seen = set()
    labels = set()
    for bone in bones:
        fields(bone, 'id parent pivot boxes', 'rotation source', at='骨骼')
        key = identifier(bone['id'])
        label=bone.get('source',key)
        require(isinstance(label,str) and label.isprintable() and 1<=len(label)<=128 and label not in labels,'原始骨骼名称重复或无效')
        labels.add(label)
        parent = bone['parent']
        require(key not in seen and key not in ('constructor','prototype'), '骨骼 ID 重复或保留')
        require(isinstance(parent,str) and (parent in seen if seen else parent==''), '第一根为根骨，其余父骨必须排在当前骨骼之前')
        vector(bone['pivot'], -64, 64, key+'.pivot')
        if 'rotation' in bone:
            vector(bone['rotation'],-360,360,key+'.rotation')
        boxes(bone['boxes'], colors, count)
        seen.add(key)
    require(colors and sum(len(b['boxes']) for b in bones) <= 128, '模型需要 1 到 128 个方块')
    fields(model['clips'], 'idle walk attack', 'dodge charge ultimate entry link' if group=='characters' else '', at='动作集')
    for state, clip in model['clips'].items():
        fields(clip,'length tracks','positions scales',at=state)
        length = number(clip['length'], 2, 400, '动作长度')
        for channel,lo,hi in [('tracks',-360,360),('positions',-64,64),('scales',0.01,8)]:
            tracks = clip.get(channel,{})
            require(isinstance(tracks,dict) and tracks.keys() <= seen, '动作引用了未知骨骼')
            for key, frames in tracks.items():
                check_keys(frames,length,lo,hi,key)


def check_keys(frames,length,lo,hi,key):
    require(isinstance(frames,list) and 1 <= len(frames) <= 64, key+' 每条轨道需要 1 到 64 帧')
    previous = -1
    for f in frames:
        require(isinstance(f,list) and len(f)==4, '关键帧格式为 [刻,X,Y,Z]')
        previous = number(f[0],previous+1,length,'关键帧时间（递增且不重复）')
        vector(f[1:],lo,hi,'关键帧向量')


def check_combo(combo):
    fields(combo,'window steps',at='连招')
    number(combo['window'],2,200,'衔接窗口')
    steps=combo['steps']
    require(isinstance(steps,list) and 1<=len(steps)<=8,'连招需要 1–8 段')
    for step in steps:
        fields(step,'name length multiplier keys',at='招式')
        name=step['name']
        require(isinstance(name,str) and name.isprintable() and 1<=len(name.strip())<=30 and '%' not in name,'招式名称须为 1–30 字，不能含 %')
        length=number(step['length'],2,80,'招式时长')
        number(step['multiplier'],0.1,5,'伤害倍率',False)
        check_keys(step['keys'],length,-360,360,name)
        require(len(step['keys'])<=24,'挥剑每段最多 24 帧')


def check_skill(skill,branch=False):
    fields(skill,'type power cooldown cost','radius angle','武器技能')
    kind = skill['type']
    require(kind in ('sweep','pulse','heal') or (branch and kind in ('launch','slam')), '未知技能类型')
    number(skill['power'], 0.5, 100, '技能强度', False)
    number(skill['cooldown'], 1, 1200, '冷却时间')
    number(skill['cost'], 0, 100, '耐久消耗')
    if kind != 'heal':
        number(skill.get('radius'), 1, 12, '技能半径', False)
    else:
        require('radius' not in skill,'治疗不需要半径')
    if kind == 'sweep':
        number(skill.get('angle'), 10, 180, '横扫角度')
    else:
        require('angle' not in skill, '只有横扫可设置角度')


def palette(model):
    nodes = model['bones'] if 'bones' in model else [model]
    return list(dict.fromkeys(b['color'].upper() for node in nodes for b in node['boxes']))


def atlas(model, tile):
    if 'sheet' in model:
        return decode(model['sheet'])
    colors = [bytes.fromhex(c[1:])+b'\xff' for c in palette(model)]
    colors += [bytes(4)]*(16-len(colors))
    return png(4*tile, 4*tile, lambda x,y:colors[y//tile*4+x//tile])


def rig_data(model):
    rig = dict(model, palette=palette(model))
    if rig.pop('sheet',None):
        rig['textured']=True
    return rig


def item_model(model, key):
    colors = palette(model)
    elements = []
    for b in model['boxes']:
        x,y,z = b['at']
        w,h,d = b['size']
        start = [8+x,-y-h,8+z]
        i = colors.index(b['color'].upper())
        u,v = i%4*4,i//4*4
        face = dict(texture='#body',uv=[u+1,v+1,u+3,v+3])
        faces={k:face for k in ('north','east','south','west','up','down')}
        if 'faces' in b:
            faces={side:dict(texture='#body',uv=uv[:4],rotation=uv[4]) for side,uv in b['faces'].items()}
        elements.append({'from':start,'to':[a+n for a,n in zip(start,b['size'])],
            'faces':faces})
    return dict(textures=dict(body=key,particle=key),elements=elements,gui_light='side',display={
        'gui':dict(rotation=[12,24,-40],scale=[1.06]*3),
        'ground':dict(translation=[0,2,0],scale=[0.55]*3),
        'thirdperson_righthand':dict(rotation=[0,90,35],translation=[0,4,1],scale=[0.9]*3),
        'thirdperson_lefthand':dict(rotation=[0,-90,-35],translation=[0,4,1],scale=[0.9]*3),
        'firstperson_righthand':dict(rotation=[0,90,22],translation=[1,4,1],scale=[0.85]*3),
        'firstperson_lefthand':dict(rotation=[0,-90,-22],translation=[1,4,1],scale=[0.85]*3)})
