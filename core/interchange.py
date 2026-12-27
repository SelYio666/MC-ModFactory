"""Local-only Blockbench cube + GeckoLib animation interchange. No embedded code runs."""
import math
import re
from copy import deepcopy
from .models import check_model, palette
from .schema import identifier, require

ZERO = (0,0,0)
COLORS = ('#6488B8','#59D8B0','#EFB65E','#A288DE','#EC8175','#31415C','#CCD6E6','#47A8CF',
          '#95C973','#EC9155','#966681','#58B7A1','#E2BBCA','#77A0C3','#F3DCA8','#57677F')
CHANNELS = {'rotation':'tracks','position':'positions','scale':'scales'}
SLOTS = {'idle':('idle','rest','hover','stand'), 'walk':('walk','run','move','fly'),
         'attack':('attack','swing','hit','slash','strike','cut','mc_chain')}


def numeric(n):
    if type(n) is str:
        require(re.fullmatch(r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?', n.strip()),'只支持数值关键帧，不执行 Molang 或脚本')
        n=float(n)
    require(type(n) in (int,float) and math.isfinite(n) and abs(n)<=100000,'数值无效或越界')
    return n


def xyz(v):
    if isinstance(v,dict):
        v=[v[k] for k in 'xyz']
    require(isinstance(v,(list,tuple)) and len(v)==3,'需要 XYZ 三维向量')
    return [numeric(n) for n in v]


def axes(v,geo,kind='position'):
    x,y,z=xyz(v)
    if kind=='scale':return [x,y,z]
    if kind=='rotation':return [x,-y,-z] if geo else [-x,y,-z]
    return [-x if geo else x,-y,z]


def delta(a,b):
    return [round(x-y,6) for x,y in zip(a,b)]


def slug(name):
    require(isinstance(name,str) and name.strip(), '骨骼没有名称')
    val=re.sub('[^a-z0-9_]+','_',name.lower()).strip('_')[:42] or 'bone'
    if not val[0].isalpha() or val in ('constructor','prototype'):val='b_'+val
    try: identifier(val)
    except ValueError:val='b_'+val
    return val


def blank_clips():
    return {slot:dict(length=40,tracks={}) for slot in SLOTS}


def geometry(doc,weapon,notes,png):
    from .sheets import texture_info, map_faces
    require(png is None or 'elements' in doc,'PNG 需与 .bbmodel 同时导入')
    info=texture_info(doc,png) if 'elements' in doc else None
    if info:
        for i,t in enumerate(info):
            w,h=t['size']
            notes.add(f'{i+1} · {t["name"]} · 保留原始 PNG · {w} × {h} · 逐面 UV')
    geo='minecraft:geometry' in doc
    if geo:
        rows=doc['minecraft:geometry']
        require(isinstance(rows,list) and len(rows)==1,'每次请选择一个 geometry')
        entries=rows[0]['bones']
        require(isinstance(entries,list) and 1<=len(entries)<=128,'geometry 需要骨骼列表')
    else:
        require(isinstance(doc.get('elements'),list),'请选择 .bbmodel 或 .geo.json 方块模型')
        entries=doc.get('groups',[])
    nodes=[];names={};uids={};seen=set();used=set();all_boxes=[]
    def make(name,parent,origin,turn,uid=None,internal=False):
        at=axes(origin,geo)
        key=slug(name)
        base=key
        n=2
        while key in used:
            key=base+'_'+str(n);n+=1
        used.add(key)
        if not internal:
            require(name not in names,'骨骼重名，请先在源工程改名 '+name)
            names[name]=key
            if uid:uids[uid]=name
            if key!=name: notes.add('已标准化骨骼名称，单独导入动画时请保持骨名一致')
        bone=dict(id=key,parent=parent[0]['id'] if parent else '',pivot=delta(at,parent[1] if parent else ZERO),boxes=[])
        if not internal and key!=name:bone['source']=name
        rotation=axes(turn,geo,'rotation')
        if any(rotation):
            require(not weapon,'立体武器仅支持轴对齐方块，请先烘焙组旋转')
            bone['rotation']=rotation
        nodes.append(bone)
        return bone,at
    def add(c,owner,i):
        if c.get('export') is False:return
        require(c.get('type','cube')=='cube','仅支持方块，不支持网格或定位器')
        if geo:
            a=xyz(c['origin']);size=xyz(c['size']);b=[x+y for x,y in zip(a,size)]
        else:
            a=xyz(c['from']);b=xyz(c['to'])
        if any(xyz(c.get('rotation',ZERO))):
            require(not weapon,'立体武器请先烘焙方块旋转')
            owner=make('part_'+str(i),owner,c['pivot' if geo else 'origin'],c['rotation'],internal=True)
        inflate=numeric(c.get('inflate',0))
        a=axes(a,geo);b=axes(b,geo)
        low=[min(x,y)-inflate for x,y in zip(a,b)]
        size=[round(abs(x-y)+2*inflate,5) for x,y in zip(a,b)]
        require(all(.01<=v<=16 for v in size),'方块尺寸需为 0.01–16，请拆分超大方块或加厚零尺寸面')
        if weapon:
            java=doc.get('meta',{}).get('model_format') in ('java_block','java_item','java_block_item','free')
            ref=[8,0,8] if java else ZERO
        else:ref=owner[1]
        color=c.get('color',i%len(COLORS))
        if type(color) is int:color=COLORS[color%len(COLORS)]
        val=dict(at=delta(low,ref),size=size,color=color)
        owner[0]['boxes'].append(val)
        all_boxes.append(val)
        if info:
            val['faces']=map_faces(c,info,doc.get('meta',{}))
        elif c.get('faces') or 'uv' in c or doc.get('textures'):
            notes.add('几何与骨骼可保留。逐面 UV、原贴图和材质将用方块标记色或默认色替代')
    if geo:
        by_name={g['name']:g for g in entries}
        require(len(entries)==len(by_name),'geometry 骨骼名称重复')
        roots=[g for g in entries if not g.get('parent')]
        base=make('factory_root',None,ZERO,ZERO,internal=True) if len(roots)!=1 else None
        built={}
        def visit(g):
            key=g['name']
            if key in built:return built[key]
            require(key not in seen,'骨骼父级有环')
            seen.add(key)
            parent=visit(by_name[g['parent']]) if g.get('parent') else base
            owner=make(key,parent,g.get('pivot',ZERO),g.get('rotation',ZERO))
            built[key]=owner
            for c in g.get('cubes',[]):add(c,owner,len(all_boxes))
            return owner
        for g in entries:visit(g)
    else:
        elements={c.get('uuid',str(i)):c for i,c in enumerate(doc['elements'])}
        groups={g['uuid']:g for g in entries}
        require(len(elements)==len(doc['elements']) and len(groups)==len(entries),'Blockbench UUID 重复')
        tree=doc.get('outliner') or list(elements)
        base=make('factory_root',None,ZERO,ZERO,internal=True) if len(tree)!=1 or isinstance(tree[0],str) else None
        def visit_bb(row,parent):
            if isinstance(row,str) and row in elements:
                require(row not in seen,'方块引用重复')
                seen.add(row);add(elements[row],parent,len(all_boxes));return
            uid=row if isinstance(row,str) else row['uuid']
            require(uid not in seen,'层级循环或重复')
            seen.add(uid)
            g=groups.get(uid,{}) if isinstance(row,str) else {**groups.get(uid,{}),**row}
            if g.get('export') is False:
                notes.add('已跳过未启用导出的组');return
            owner=make(g['name'],parent,g.get('origin',ZERO),g.get('rotation',ZERO),uid)
            for child in g.get('children',[]):visit_bb(child,owner)
        for row in tree:visit_bb(row,base)
        if elements.keys()-seen:notes.add('已跳过未被层级引用的方块')
    require(all_boxes,'未发现可用的方块')
    if weapon:
        if doc.get('animations'):notes.add('武器模型为静态。请在挥剑与连招中编辑玩家动作')
        model=dict(boxes=all_boxes)
    else:
        model=dict(bones=nodes,clips=blank_clips())
    if info:
        if len(info)==1:
            model['sheet']=info[0]['sheet']
        else:
            model['sheets']=[dict(name=t['name'],sheet=t['sheet']) for t in info]
    return model,names,uids


def clips_from(doc,uids,notes):
    raw=doc.get('animations',{})
    if isinstance(raw,dict):return raw,True
    require(isinstance(raw,list),'动画列表格式错误')
    clips={}
    for clip in raw:
        bones={}
        for uid,a in clip.get('animators',{}).items():
            if a.get('type','bone')!='bone':
                notes.add('已跳过非骨骼事件与特效');continue
            require(not a.get('rotation_global'),'暂不支持全局旋转')
            name=uids.get(uid,a.get('name'))
            channels=bones.setdefault(name,{})
            for k in a.get('keyframes',[]):
                channel=k['channel']
                if channel not in CHANNELS:
                    notes.add('已跳过非变换轨道');continue
                require(len(k['data_points'])==1,'请先将跳变关键帧烘焙为单值帧')
                frames=channels.setdefault(channel,{})
                time=k['time']
                require(time not in frames,'同一时间存在重复帧')
                frames[time]=dict(vector=k['data_points'][0],easing=k.get('interpolation','linear'))
        require(clip['name'] not in clips,'动画名称重复')
        clips[clip['name']]=dict(bones=bones,animation_length=clip.get('length',0))
    return clips,False


def to_ticks(seconds):
    return int(math.floor(numeric(seconds)*20+.5))


def parse_track(data,geo,kind,notes):
    if isinstance(data,(list,int,float,str)) or (isinstance(data,dict) and 'vector' in data):
        data={'0':data}
    require(isinstance(data,dict) and 1<=len(data)<=128,'每条通道需要 1–128 个关键帧')
    frames={}
    for time,value in data.items():
        t=to_ticks(time)
        require(numeric(time)>=0 and t<=400,'动作时间须为 0–20 秒')
        if isinstance(value,dict):
            if value.get('easing','linear')!='linear' or value.get('lerp_mode','linear')!='linear':
                notes.add('非线性缓动将转换为线性插值')
            if 'pre' in value and 'post' in value and value['pre']!=value['post']:
                notes.add('跳变帧取 post 值')
            value=value.get('vector',value.get('post',value.get('pre')))
        if kind=='scale' and isinstance(value,(int,float,str)):value=[value]*3
        if abs(numeric(time)*20-t)>.0001:notes.add('时间将四舍五入至游戏刻，同刻取较晚帧')
        if t in frames and frames[t][0]>numeric(time):continue
        frames[t]=(numeric(time),axes(value,geo,kind))
    return [[t,*frames[t][1]] for t in sorted(frames)]


def transcode(group,doc,current=None,animation=None,selection=None,png=None):
    slots=dict(SLOTS,dodge=('dodge','evade'),charge=('charge','hold'),ultimate=('ultimate','burst'),entry=('entry','switch'),link=('link','relay','qte')) if group=='characters' else SLOTS
    require(group in ('mobs','weapons','characters') and isinstance(doc,dict),'无效的模型文件')
    notes=set()
    if 'elements' in doc or 'minecraft:geometry' in doc:
        model,names,uids=geometry(doc,group=='weapons',notes,png)
    elif 'animations' in doc:
        require(png is None,'PNG 需与 .bbmodel 同时导入')
        require(current and group in ('mobs','characters'),'请先创建或导入骨骼模型，再导入动画')
        check_model(group,current)
        model=deepcopy(current);uids={}
        names={b.get('source',b['id']):b['id'] for b in model['bones']}
    else:raise ValueError('无法识别模型，支持 .bbmodel、.geo.json 和 .animation.json')
    if group=='weapons':
        require(not animation,'武器模型不能附加生物动画')
        clips={};geo=False
    else:
        clips,geo=clips_from(animation or doc,uids,notes)
        if animation and doc.get('animations'):notes.add('已优先使用单独选择的动画文件')
    require(len(clips)<=128 and all(isinstance(n,str) and 0<len(n)<=160 for n in clips),'动画名称或数量不符合限制')
    if selection is None:
        selection={}
        for name in clips:
            suffix=name.lower().split('.')[-1]
            for slot,aliases in slots.items():
                if suffix in aliases:selection.setdefault(slot,name)
        if clips and not selection:selection['idle']=next(iter(clips))
    require(isinstance(selection,dict) and selection.keys()<=slots.keys(),'未知的动作槽')
    for slot,name in selection.items():
        require(name in clips,'找不到动画')
        source=clips[name]
        length=max(2,to_ticks(source.get('animation_length',0)))
        clip=dict(length=length,tracks={})
        for original,channels in source['bones'].items():
            bone=names.get(original) or slug(original)
            if bone not in names.values():
                notes.add('跳过无法匹配的骨骼 '+str(original)[:45]);continue
            for kind,data in channels.items():
                if kind not in CHANNELS:
                    notes.add('已忽略非变换通道');continue
                if not data and isinstance(data,dict):continue
                keys=parse_track(data,geo,kind,notes)
                clip['length']=max(clip['length'],keys[-1][0])
                clip.setdefault(CHANNELS[kind],{})[bone]=keys
        require(any(clip.get(k) for k in CHANNELS.values()),'没有匹配的骨骼轨道，请更换动画或检查名称')
        model['clips'][slot]=clip
    if len(set(selection.values()))<len(clips):notes.add('仅导入已分配到动作槽的动画')
    check_model(group,model)
    return dict(model=model,choices=list(clips),selection=selection,notes=sorted(notes))


def convert(*args):
    try:return transcode(*args)
    except (KeyError,TypeError,IndexError,AttributeError,OverflowError,RecursionError) as err:
        raise ValueError('模型或动画结构不完整，请检查骨骼、方块和关键帧字段') from err


def gecko_animations(model):
    check_model('mobs',model)
    out={}
    labels={b['id']:b.get('source',b['id']) for b in model['bones']}
    for state,clip in model['clips'].items():
        bones={}
        for kind,field in CHANNELS.items():
            for key,frames in clip.get(field,{}).items():
                bones.setdefault(labels[key],{})[kind]={str(f[0]/20):dict(vector=axes(f[1:],True,kind),easing='linear') for f in frames}
        if bones:
            out['animation.factory.'+state]={'animation_length':clip['length']/20,'loop':state!='attack','bones':bones}
    require(out,'没有可导出的动画轨道')
    return dict(format_version='1.8.0',animations=out)
