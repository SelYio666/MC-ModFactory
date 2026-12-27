"""MMD-specific checks shared by the workbench and command line."""
from .schema import require

MODES = ('full','rigid','off')


def configure(mesh, q):
    """Keep imported sections intact when opting out of a simulation stage."""
    mode = q.get('physics') or mesh.get('physics','full')
    require(mode in MODES, '物理模式应为 full / rigid / off')
    mesh['physics'] = mode
    engine = q.get('engine') if q.get('engine') is not None else mesh.get('engine','bullet')
    require(engine in ('bullet','java'),'物理引擎应为 bullet 或 java')
    mesh['engine'] = engine
    iterations = q.get('solverIterations')
    if iterations is None:
        iterations = mesh.get('solverIterations',14)
    require(type(iterations) is int and 4<=iterations<=48,'约束迭代次数应为 4 到 48 的整数')
    mesh['solverIterations'] = iterations
    for key in ('enableIk','enableExpressions','terrain'):
        setting = q.get(key)
        if setting is not None:
            require(type(setting) is bool,'模型开关必须是布尔值')
            mesh[key] = setting
    material = q.get('cloth')
    if material is not None:
        require(mode=='full', '自动布料需要开启完整物理')
        require(type(material) is int and 0<=material<len(mesh['materials']), '布料材质序号越界，从 0 开始')
        require(not any(s['material']==material for s in mesh['soft']), '此材质已定义柔体')
        vertices = _surface(mesh, material)
        points = mesh['vertices']
        top = max(points[i][1] for i in vertices)
        bottom = min(points[i][1] for i in vertices)
        pins = [i for i in sorted(vertices) if points[i][1]>=top-.04*(top-bottom)]
        require(0<len(pins)<len(vertices),'无法确定布料的上边缘')
        mesh['soft'].append(dict(shape=0,material=material,group=0,mask=0,flags=1,distance=2,clusters=0,
             mass=.35,margin=.006,aero=0,config=[1,.04,.08,0,0,0,.3,0,1,1,1,.95],
             cluster=[1,1,1,.5,.5,.5],iterations=[1,5,0,0],stiffness=[.88,.4,.6],anchors=[],pins=pins))
    if mode=='full':
        nodes = faces = 0
        seen = set()
        require(len(mesh['soft'])<=64,'单个模型最多 64 个柔体')
        for soft in mesh['soft']:
            index = soft['material']
            surface = _surface(mesh,index)
            require(index not in seen,'同一材质不能重复定义柔体')
            seen.add(index)
            require(all(p in surface for p in soft['pins']) and all(a[1] in surface for a in soft['anchors']),
                    '锚点或钉点不属于柔体材质')
            nodes += len(surface)
            faces += mesh['materials'][index]['count']//3
        require(nodes<=12000 and faces<=60000,'布料最多 12000 个顶点和 60000 个三角面')


def _surface(mesh, material):
    start = sum(m['count'] for m in mesh['materials'][:material])
    count = mesh['materials'][material]['count']
    require(count>0, '柔体材质没有三角面')
    return set(mesh['indices'][start:start+count])


def merge_motion(mesh, clip, data, aliases):
    from .vmd_motion import read_motion
    from .mmd_sections import motion_extras
    # Validate the complete VMD before interpreting auxiliary tracks.
    anim, notes = read_motion(data,mesh['names'],mesh['scale'],aliases,allow_empty=True)
    extra, warnings = motion_extras(data,mesh.get('morphs',[]),mesh['names'],aliases)
    notes.extend(warnings)
    if mesh.get('version')==2:
        controllers = {str(chain['controller']) for chain in mesh['ik']}
        invalid = set(extra['ikSwitch'])-controllers
        for key in invalid:
            del extra['ikSwitch'][key]
        if invalid:
            notes.append(f'忽略 {len(invalid)} 条未匹配到 IK 控制骨的开关轨。')
    has_expression = bool(extra['expressions'])
    has_ik = bool(extra['ikSwitch'])
    require(anim['tracks'] or has_expression or has_ik, 'VMD 没有骨骼、表情或 IK 开关能匹配该模型')
    old = mesh['animations'].get(clip,{})
    overlay = not anim['tracks']
    if overlay and old.get('tracks'):
        anim['tracks'] = old['tracks']
        notes.insert(0,'已保留原动作的骨骼轨道。')
    for key in ('expressions','ikSwitch'):
        anim[key] = {**old.get(key,{}),**extra[key]} if overlay else extra[key]
    streams = [frames for key in ('tracks','expressions','ikSwitch') for frames in anim[key].values()]
    anim['duration'] = max(1/30,max(frames[-1][0] for frames in streams))
    mesh['animations'][clip] = anim
    return notes


def features(mesh):
    deform = mesh.get('deform',{})
    return dict(sdef=sum(v[0]==3 for v in deform.values()),qdef=sum(v[0]==4 for v in deform.values()),
                engine=mesh.get('engine','bullet'),terrain=mesh.get('terrain',True),solverIterations=mesh.get('solverIterations',14),
                physics=mesh.get('physics','off'),enableIk=mesh.get('enableIk',True),
                enableExpressions=mesh.get('enableExpressions',True),
                **{key:len(mesh.get(key,[])) for key in ('ik','morphs','bodies','joints','soft')})


def preview_data(mesh,lookup):
    result = []
    for morph in mesh.get('morphs',[]):
        typ = morph['type']
        rows = morph['rows']
        if typ==1:
            rows = [[lookup[r[0]],*r[1:]] for r in rows if r[0] in lookup]
        elif typ not in (0,9):
            rows = []
        result.append([typ,rows])
    return result
