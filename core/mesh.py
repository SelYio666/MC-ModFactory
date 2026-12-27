"""Local PMX/VMD conversion. Only normalized game resources enter a generated JAR."""
import base64
import hashlib
import io
import json
import re
import struct
import uuid
import zipfile

from .pixels import png
from .pmx_mesh import read_mesh
from .texture_resolver import TextureIndex
from .schema import require, identifier, read, unique
from .textures import check_png, SIGNATURE

MB = 1024**2
ACTIONS = ('idle','walk','attack','dodge','charge','ultimate','entry','link')
WHITE = png(2, 2, lambda x,y:b'\xff'*4)
SUFFIXES = ('.pmx','.vmd','.png','.jpg','.jpeg','.tga','.bmp','.sph','.spa','.webp','.dds','.tif','.tiff')


def clean(name):
    require(isinstance(name, str) and 0 < len(name) <= 1024 and name.isprintable()
            and ':' not in name, '素材文件名无效')
    name = name.replace('\\', '/')
    while name.startswith('./'):
        name = name[2:]
    require(not set(name.split('/')).intersection(('', '.', '..')), '素材路径不能越界')
    return name


def collect(entries):
    """Read an upload in memory. Never extract user-controlled paths."""
    files = {}
    total = 0

    def put(name, data):
        nonlocal total
        name = clean(name)
        if name.lower().endswith(SUFFIXES):
            require(name not in files, f'重复素材路径 {name}')
            total += len(data)
            require(total <= 192*MB and len(data) <= 64*MB, '素材解压后限 192 MiB，单项限 64 MiB')
            files[name] = data

    for name, data in entries:
        if not name.lower().endswith('.zip'):
            put(name, data)
            continue
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            require(len(z.infolist()) <= 4096, '每包最多 4096 个条目')
            for item in z.infolist():
                if item.is_dir():
                    continue
                key = clean(item.filename)
                if key.lower().endswith(SUFFIXES):
                    require(not item.flag_bits & 1 and item.compress_type in (0,8), '仅接受未加密的普通 ZIP')
                    require(item.file_size <= 64*MB and item.file_size+total <= 192*MB, '压缩包解压超限')
                    put(key, z.read(item))
    require(len(files) <= 4096, '素材条目过多')
    return files


def texture(data, name):
    if data.startswith(SIGNATURE) and len(data) >= 29:
        _, _, depth, mode, _, _, interlace = struct.unpack('>IIBBBBB',data[16:29])
        if (depth, mode, interlace) in ((8,2,0),(8,6,0)):
            return check_png(data, name, mesh=True)
    try:
        from PIL import Image
    except ImportError:
        raise ValueError(f'{name} 需安装 Pillow 或转为 8 位 RGB/RGBA PNG') from None
    try:
        with Image.open(io.BytesIO(data),formats=('PNG','JPEG','BMP','TGA','WEBP','DDS','TIFF')) as im:
            require(max(im.size) <= 4096, f'{name} 宽高最多 4096')
            out = io.BytesIO()
            im.convert('RGBA').save(out,format='PNG')
            return check_png(out.getvalue(), name, mesh=True)
    except (Image.DecompressionBombError, OSError, SyntaxError, struct.error) as ex:
        raise ValueError(f'无法读取贴图 {name}') from ex


def pick(files, key, suffix, required):
    choices = [k for k in files if k.lower().endswith(suffix)]
    if key:
        require(key in choices, f'找不到 {key}，可选文件 {choices[:10]}')
        return key
    if not choices and not required:
        return None
    require(len(choices)==1, f'请明确选择一个 {suffix}，可选文件 {choices[:10]}')
    return choices[0]


def convert(files, q, existing=None):
    from .mmd import merge_motion, configure
    clip = q.get('clip','idle')
    require(clip in ACTIONS, '动作槽无效')
    warnings = []
    pmx = pick(files, q.get('model'), '.pmx', existing is None)
    if q.get('static'):
        require(pmx and not q.get('motion'), '仅模型模式需要 PMX，不能同时指定动作')
        motion = None
    else:
        motion = pick(files, q.get('motion'), '.vmd', not pmx)
    images = {}
    if pmx:
        mesh = read_mesh(files[pmx], q.get('height',1.8))
        mesh.update(version=2, animations={})
        warnings.extend(mesh.pop('warnings'))
        from .mmd_match import right_hand
        grip = right_hand(mesh['names'])
        if grip is not None:
            mesh['grip'] = grip
        cache = {}
        repair = q.get('repair',False)
        overrides = q.get('texture_map',{})
        require(type(repair) is bool and isinstance(overrides,dict) and len(overrides)<=256
                and all(isinstance(k,str) and isinstance(v,str) and k and v for k,v in overrides.items()),
                '贴图映射应为原贴图名到包内路径的 JSON 对象')
        refs = {mat['texture'] for mat in mesh['materials'] if mat['texture']}
        candidates = [name for name in files if name.lower().endswith(SUFFIXES[2:])]
        require(set(overrides)<=refs and set(overrides.values())<=set(candidates),'贴图映射的名称或包内路径不存在')
        index = TextureIndex(candidates)
        reported = set()
        for mat in mesh['materials']:
            ref = mat['texture'] if mat['count'] else ''
            path = None
            if ref:
                if ref in overrides:
                    path, reason = overrides[ref], '指定映射'
                else:
                    path,reason = index.resolve(ref,pmx,repair)
                if ref not in reported:
                    reported.add(ref)
                    if path is None:
                        require(repair or q.get('fallback') is True, f'贴图未找到 {ref}。请一并上传，或允许缺图时使用材质色。')
                        warnings.append('改用材质色 · '+ref[:160]+' · 包内无匹配图片')
                    elif reason and (repair or ref in overrides):
                        warnings.append(f'贴图修复 · {reason} · {ref[:110]} → {path[:150]}')
            if path not in cache:
                data = texture(files[path],path) if path else WHITE
                key = hashlib.sha256(data).hexdigest()[:24]+'.png'
                cache[path] = key
                images[key] = data
                require(sum(map(len,images.values())) <= 64*MB, '转换后贴图总量超过 64 MiB')
            mat['texture'] = cache[path]
    else:
        mesh, images = existing
    if motion:
        aliases = q.get('aliases')
        if aliases is None:
            aliases = {}
        require(isinstance(aliases,dict) and len(aliases)<=2048 and
                all(isinstance(k,str) and isinstance(v,str) and k and v for k,v in aliases.items()),
                '骨骼映射必须是 VMD 名到 PMX 名的 JSON 对象')
        warnings.extend(merge_motion(mesh,clip,files[motion],aliases))
    if mesh.get('version')==2:
        configure(mesh,q)
    else:
        warnings.append('这是旧版网格，请重新导入 PMX 才能恢复 SDEF、QDEF、IK、表情与物理参数。')
    require(sum(len(t) for a in mesh['animations'].values() for key in ('tracks','expressions','ikSwitch')
                for t in a.get(key,{}).values())<=300000,'角色全部动作合计最多 30 万个关键帧')
    return mesh, images, warnings


def encoded(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()


def pack(mesh, images):
    raw = encoded(mesh)
    # At export, each texture gets a namespace-local prefix based on a role ID of at most 48 bytes.
    require(len(raw)+80*len(mesh['materials']) <= 64*MB, '网格数据超过 64 MiB')
    out = io.BytesIO()
    with zipfile.ZipFile(out,'w') as archive:
        for key, data in [('mesh.json',raw),*sorted(images.items())]:
            archive.writestr(zipfile.ZipInfo(key),data,compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def location(folder, key):
    require(isinstance(key,str) and re.fullmatch('[a-f0-9]{64}',key),'模型文件摘要无效')
    path = folder/'meshes'/(key+'.zip')
    require(path.resolve()==path.absolute(), '模型文件不得使用链接')
    return path


def unpack(folder, key):
    path = location(folder,key)
    require(path.is_file() and path.stat().st_size <= 130*MB, '缺少转换模型或大小异常 '+path.name)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==key,'转换模型文件发生变化，请重新转换')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names)==len(set(names))<=257 and 'mesh.json' in names
                and z.getinfo('mesh.json').file_size<=64*MB
                and sum(a.file_size for a in z.infolist())<=128*MB, '转换包结构异常')
        mesh = json.loads(z.read('mesh.json'),object_pairs_hook=unique)
        images = {}
        for name in names:
            if name!='mesh.json':
                require(re.fullmatch('[a-f0-9]{24}\\.png',name) and z.getinfo(name).file_size <= 32*MB, '贴图路径无效')
                images[name] = check_png(z.read(name),name,mesh=True)
    require(mesh['version'] in (1,2) and all(m['texture'] in images for m in mesh['materials']), '网格缺少贴图')
    return mesh, images


def resources(folder, role, assets, *, engines=None):
    name = identifier(role['id'])
    mesh, images = unpack(folder, role['mesh'])
    prefix = 'textures/factory_mesh/'+name+'/'
    files = {assets+prefix+k:v for k,v in images.items()}
    for material in mesh['materials']:
        material['texture'] = prefix+material['texture']
    if mesh.get('physics') in ('rigid','off'):
        mesh['soft'] = []
    if mesh.get('physics')=='off':
        mesh['bodies'],mesh['joints'] = [],[]
    if not mesh.get('enableIk',True):
        mesh['ik'] = []
        for anim in mesh['animations'].values():
            anim.pop('ikSwitch',None)
    if mesh['version']==2:
        chains = mesh.get('ik',[])
        mesh['afterIk'] = [chain for chain in chains if chain.get('after')]
        mesh['ik'] = [chain for chain in chains if not chain.get('after')]
    if not mesh.get('enableExpressions',True):
        mesh['morphs'] = []
        for anim in mesh['animations'].values():
            anim.pop('expressions',None)
    for morph in mesh.get('morphs',[]):
        morph.pop('names',None)
        if morph['type']==10 and not mesh.get('bodies'):
            morph['rows'] = []
    for key in ('names','scale','materialNames'):
        mesh.pop(key,None)
    if engines is not None and (mesh.get('bodies') or mesh.get('soft')):
        engines.add(mesh.get('engine','bullet'))
    raw = encoded(mesh)
    require(len(raw)<=64*MB,'游戏模型文件过大')
    files[assets+'factory_mesh/'+name+'.json'] = raw
    return files


def summary(mesh, images, warnings):
    from .mmd import features
    return dict(features=features(mesh),vertices=len(mesh['vertices']), triangles=len(mesh['indices'])//3,
                bones=len(mesh['bones']), materials=len(mesh['materials']), textures=len(images),
                animations={k:dict(seconds=round(a['duration'],3),tracks=len(a['tracks']),expressions=len(a.get('expressions',{})),
                                    switches=len(a.get('ikSwitch',{})),
                                    keys=sum(len(t) for t in a['tracks'].values()))
                            for k,a in mesh['animations'].items()},warnings=warnings[:25])


def dispatch(studio, folder, q):
    from .studio import digest, atomic
    from .mmd import configure
    from .starbud import demo_files
    project = read(folder/'project.json')
    role = next((r for r in project.get('characters',[]) if r['id']==q.get('role')),None)
    require(role,'请先新建角色或选择已有角色')
    action = q['action']
    if action=='mesh_remove':
        require(role.pop('mesh',None), '角色没有绑定转换模型')
        return studio.write(folder,project,None,None)
    if action=='mesh_apply':
        job = studio.mesh_previews.get(q.get('token'))
        require(job and job[:3]==(folder,role['id'],q['rev']),'预览已失效，请重新转换')
        raw = job[3]
        key = hashlib.sha256(raw).hexdigest()
        path = location(folder,key)
        path.parent.mkdir(exist_ok=True)
        if path.exists():
            require(path.read_bytes()==raw,'存在同名损坏模型，请检查 meshes 目录')
        else:
            atomic(path,raw)
        role['mesh'] = key
        result = studio.write(folder,project,None,None)
        del studio.mesh_previews[q['token']]
        return result
    replaced = False
    if action=='mesh_current':
        require(role.get('mesh'),'角色尚未绑定模型')
        mesh, images = unpack(folder,role['mesh'])
        notes = []
        token = None
    else:
        require(action=='mesh_preview','未知转换操作')
        settings = q.get('settings_only') is True
        require(not settings or not any(q.get(k) for k in ('demo','motion_only','files','static')),
                '调整模拟设置时请勿指定新模型或动作')
        if q.get('demo') is True:
            files = demo_files()
        elif settings:
            require(role.get('mesh'), '请先绑定模型')
            files = {}
        else:
            uploads = q.get('files')
            require(isinstance(uploads,list) and 1<=len(uploads)<=256, '请选择模型、动作或 ZIP')
            files = collect((u['name'],base64.b64decode(u['data'],validate=True)) for u in uploads)
        if q.get('motion_only'):
            require(role.get('mesh') and not q.get('model') and not q.get('static'), '请先绑定模型，再单独更新动作')
            files = {k:v for k,v in files.items() if k.lower().endswith('.vmd')}
        old = None
        replaced = any(n.lower().endswith('.pmx') for n in files)
        if not replaced and role.get('mesh'):
            old = unpack(folder,role['mesh'])
            if settings:
                require(old[0].get('version')==2, '请重新导入原始 PMX，旧版网格不含模拟参数')
                configure(old[0],q)
        if settings:
            mesh, images = old
            notes = []
        else:
            mesh, images, notes = convert(files,q,old)
        require(digest(folder)==q['rev'],'转换期间项目已更改')
        notes.sort(key=lambda note: not note.startswith(('改用材质色','贴图修复')))
        token = uuid.uuid4().hex
        raw = pack(mesh,images)
        # Independent tabs can preview different roles. Bound memory and expire oldest first.
        cache = studio.mesh_previews
        while cache and (len(cache)>=4 or sum(len(job[3]) for job in cache.values())+len(raw)>144*MB):
            del cache[next(iter(cache))]
        cache[token] = (folder,role['id'],q['rev'],raw)
    report = summary(mesh,images,notes)
    report['model_replaced'] = replaced
    if len(notes)>25:
        report['warnings'].append(f'另有 {len(notes)-25} 项提示未展开，建议检查骨骼匹配和素材完整性。')
    if not q.get('no_view'):
        labels = mesh.get('materialNames') or ['']*len(mesh['materials'])
        used = {s['material'] for s in mesh.get('soft',[])}
        report['surfaces'] = [dict(label=labels[i][:96],faces=m['count']//3,soft=i in used)
                              for i,m in enumerate(mesh['materials'])]
        report['legacy'] = mesh['version']==1
        # Only send a bounded local viewport to the browser. Conversion always keeps all faces.
        idx = mesh['indices']
        stride = max(1, (len(idx)//3+47999)//48000)
        faces, points, lookup = [], [], {}
        offset = 0
        materials, textures = [], {}
        budget = 24*MB
        for mat in mesh['materials']:
            texture_id = mat['texture']
            if texture_id not in textures and images[texture_id]!=WHITE:
                data = images[texture_id]
                if len(data)<=budget:
                    textures[texture_id] = base64.b64encode(data).decode('ascii')
                    budget -= len(data)
                else:
                    textures[texture_id] = None
            surface = len(materials)
            materials.append([*mat['rgba'],texture_id])
            for i in range(offset,offset+mat['count'],3*stride):
                ids = []
                for j in idx[i:i+3]:
                    if j not in lookup:
                        lookup[j] = len(points)
                        v = mesh['vertices'][j]
                        points.append([*v[:3],*v[8:]])
                    ids.append(lookup[j])
                faces.append([*ids,surface])
            offset += mat['count']
        motions = mesh['animations']
        clip = motions.get(q.get('clip')) or motions.get('idle') or next(iter(motions.values()),None)
        from .mmd import preview_data
        from .live_preview import topology
        simulation = topology(mesh,lookup,points)
        deform = mesh.get('deform',{})
        # topology can append unseen cloth vertices. Remap all indexed channels last.
        report['view'] = dict(morphs=preview_data(mesh,lookup),points=points,faces=faces,
                              uv=[mesh['vertices'][i][6:8] for i in lookup],
                              deform={j:deform[str(i)] for i,j in lookup.items() if str(i) in deform},
                              ik=mesh.get('ik',[]) if mesh.get('enableIk',True) else [],
                              materials=materials,textures=textures,
                              bones=mesh['bones'],clip=clip,sampled=stride>1,simulation=simulation,
                              grants=mesh.get('grants',[]),
                              names=[[s[:96] for s in pair] for pair in mesh.get('names',[])])
    return dict(report=report,token=token)


def cli(root, a):
    from .studio import Studio, digest
    studio = Studio(root)
    folder = studio.folder(a.id)
    q = dict(action='mesh_preview',mid=a.id,role=a.role,rev=digest(folder),no_view=True,
             clip=a.clip,model=a.model,motion=a.motion,height=a.height,fallback=a.fallback,demo=a.demo,
             repair=a.repair_textures,texture_map=read(a.texture_map) if a.texture_map else {},
             engine=a.engine,terrain=a.terrain,solverIterations=a.iterations,
             physics=a.physics,enableIk=a.ik,enableExpressions=a.expressions,cloth=a.cloth,
             static=a.static,motion_only=a.motion_only,aliases=read(a.aliases) if a.aliases else {})
    require(not (a.demo and (a.files or a.motion_only)), '演示请勿同时传入其他文件或仅动作参数')
    require(len(a.files)<=256 and sum(p.stat().st_size for p in a.files)<=192*MB,'输入总量不得超过 192 MiB')
    q['files'] = [dict(name=p.name,data=base64.b64encode(p.read_bytes())) for p in a.files]
    result = studio.dispatch(q)
    print(json.dumps(result['report'],ensure_ascii=False,indent=2))
    if a.apply:
        studio.dispatch(dict(q,action='mesh_apply',token=result['token']))
        print('已绑定到角色',a.role)
    else:
        print('仅预览。添加 --apply 写入项目。')
