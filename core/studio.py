"""Local workbench operations. Mutations are serialized and revision checked."""
import base64
import hashlib
import os
from pathlib import Path
import re
import threading
import time
import uuid

from .preflight import inspect_project
from .recovery import list_backups, load_backup
from .build import inspect_assets, ROOT, produce, verify, environment
from .schema import read, validate, identifier, require, vanilla_items
from .neoforge import pretty, render
from .extensions import GEAR, discover, install
from .textures import texture, paint, check_png


def plain(path):
    require(path.resolve()==path, '工作台不读写链接目录，请使用本地普通目录')
    return path


def atomic(path, data):
    tmp = path.with_name('.save-'+uuid.uuid4().hex)
    try:
        with tmp.open('xb') as out:
            out.write(data)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def digest(folder):
    h = hashlib.sha256((folder/'project.json').read_bytes())
    manifest=plain(folder/'assets_manifest.json')
    if manifest.is_file():
        h.update(manifest.read_bytes())
    for f in sorted(plain(folder/'textures').glob('*.png')):
        plain(f)
        info = f.stat()
        h.update(f'{f.name}|{info.st_size}|{info.st_mtime_ns}'.encode())
    return h.hexdigest()


def image(data):
    return 'data:image/png;base64,'+base64.b64encode(data).decode('ascii')


class Studio:
    def __init__(self, root=ROOT):
        self.root = Path(root).resolve()
        self.projects = plain(self.root/'projects')
        self.projects.mkdir(exist_ok=True)
        self.lock = threading.RLock()
        from .ai_studio import Assistant
        self.assistant=Assistant(self)
        from .production import Production
        self.production = Production(self)
        from .autopilot import Autopilot
        self.autopilot = Autopilot(self)
        self.mesh_previews = {}
        self.job = {}
        self.current = None

    def folder(self, mid):
        folder = plain(self.projects/identifier(mid,True))
        require(plain(folder/'project.json').is_file(), '找不到项目配置')
        return folder

    def overview(self):
        projects = []
        for f in sorted(self.projects.iterdir()):
            try:
                p = read(self.folder(f.name)/'project.json')
                projects.append(dict(id=f.name,name=p['name']))
            except (OSError,ValueError,KeyError,TypeError):
                continue
        try:
            exe, env = environment(self.root,inspect=True)
            doctor = dict(ok=True, java=env['JAVA_HOME'], gradle=exe)
            try:
                environment(self.root)
                doctor['msg']='JDK 21 与 Gradle 9.2.1 就绪'
            except ValueError as err:
                doctor.update(ok=False,msg=str(err))
        except (OSError,ValueError) as err:
            doctor = dict(ok=False,msg=str(err))
        return dict(projects=projects,plugins=discover(self.root),doctor=doctor,catalog=sorted(vanilla_items() or []))

    def project(self, folder):
        p = read(folder/'project.json')
        require(p['id']==folder.name,'模组 ID 与项目目录不一致')
        icons, custom, warnings = {}, [], []
        for kind in GEAR:
            for x in p.get(kind,[]):
                key = identifier(x['id'])
                uploaded = plain(folder/'textures'/(key+'.png')).exists()
                if uploaded:
                    custom.append(key)
                try:
                    if uploaded:
                        # Thumbnails stay small even for projects with large PNGs.
                        if (folder/'textures'/(key+'.png')).stat().st_size > 65536:
                            continue
                    icons[key] = image(texture(folder,x,kind=='blocks'))
                except (ValueError, OSError, KeyError) as err:
                    warnings.append(str(err))
        return dict(project=p,rev=digest(folder),icons=icons,custom=custom,warnings=warnings)

    def write(self, folder, p, changed, png):
        validate(p,folder.name)
        from .mesh import location
        for role in p.get('characters', []):
            if 'mesh' in role:
                require(location(folder,role['mesh']).is_file(),
                        '缺少角色绑定的转换包，请从原项目复制 meshes 目录或先解除绑定')
        path = folder/'project.json'
        backup = plain(folder/'history')/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8])
        backup.mkdir(parents=True)
        (backup/'project.json').write_bytes(path.read_bytes())
        target = old = None
        if changed:
            target = plain(folder/'textures'/(identifier(changed)+'.png'))
            target.parent.mkdir(exist_ok=True)
            old = target.read_bytes() if target.exists() else None
            if old is not None:
                (backup/target.name).write_bytes(old)
        try:
            if target:
                if png is None:
                    target.unlink(missing_ok=True)
                else:
                    atomic(target,png)
            atomic(path,pretty(p))
        except Exception:
            if target:
                if old is None:
                    target.unlink(missing_ok=True)
                else:
                    atomic(target,old)
            raise
        return self.project(folder)

    def builds(self, mid):
        base = plain(self.root/'builds'/mid)
        records = []
        for d in sorted(base.glob('r*'),key=lambda x:x.stat().st_mtime,reverse=True):
            if not re.fullmatch('r[0-9]+',d.name):
                continue
            report = plain(d/'report.json')
            if report.is_file():
                try:
                    row = read(report)
                    records.append(dict(row,run=d.name,date=time.strftime('%Y-%m-%d %H:%M',time.localtime(report.stat().st_mtime))))
                except ValueError:
                    pass
        return records[:50]

    def status(self):
        out = dict(self.job)
        if self.current:
            logfile = self.current/'gradle.log'
            if logfile.is_file():
                with logfile.open('rb') as file:
                    file.seek(max(0,logfile.stat().st_size-6000))
                    out['log']=file.read().decode('utf8','replace')
        return out

    def run(self, mid, mode, online, *, automatic=None):
        def started(directory):
            with self.lock:
                self.current = directory
                self.job['run'] = directory.name
                if automatic:
                    automatic.update(run=directory.name)
        try:
            directory = produce(self.root,mid,mode,online,on_start=started)
            if automatic:
                automatic.update(stage='verify',message='正在核验构建产物和独立评审记录')
            report = verify(directory)
            if automatic:
                automatic.check_result(directory,report)
            result = dict(state='success',report=report)
        except Exception as err:
            result = dict(state='failed',message=str(err))
        with self.lock:
            self.job.update(result)
            self.job['ai_pending']=not automatic and result['state']=='failed' and mid in self.assistant.auto
            run=self.job.get('run')
        # A batch authorizes the planned rows only. Never bill an extra log analysis.
        if not automatic and result['state']=='failed':
            self.assistant.on_failure(mid,run)
            with self.lock:
                if self.job.get('run')==run and self.job.get('mid')==mid:self.job['ai_pending']=False
        return result

    def dispatch(self, q):
        if str(q.get('action','')).startswith('auto_'):
            return self.autopilot.dispatch(q)
        if str(q.get('action','')).startswith('prod_'):
            return self.production.dispatch(q)
        if str(q.get('action','')).startswith('ai_'):
            return self.assistant.dispatch(q)
        with self.lock:
            action, mid = q['action'], q.get('mid')
            if action in ('build','save','restore','mesh_apply','mesh_remove'):
                require(not self.autopilot.busy(None if action=='build' else mid),'自动制作进行中，请先停止或等待完成')
            if action=='convert':
                from .interchange import convert
                return convert(q['group'],q['document'],q.get('current'),q.get('animation'),q.get('selection'),q.get('png'))
            if action=='gecko':
                from .interchange import gecko_animations
                return gecko_animations(q['model'])
            if action in ('role_default','role_skin','role_import'):
                from .roles import check_role, skin
                if action=='role_default':
                    return read(ROOT/'examples/tide.character.json')
                if action=='role_skin':
                    r=dict(id='preview',color=q['color'],hair=q['hair'])
                    require(all(re.fullmatch('#[a-fA-F0-9]{6}',r[k]) for k in ('color','hair')),'颜色无效')
                    return image(skin(r))
                check_role(q['role'])
                return q['role']
            if action=='arts_default':
                return read(ROOT/'examples/aurora.arts.json')
            if action=='combo':
                from .models import check_combo
                combo=q['combo'] if 'combo' in q else read(ROOT/'examples/cascade.combo.json')
                check_combo(combo)
                return combo
            if action in ('model','model_default'):
                from .models import check_model
                group = q['group']
                require(group in ('mobs','weapons','characters'), '未知模型类型')
                if action=='model':
                    model = q['model']
                else:
                    filename = 'mariner.model.json' if group=='characters' else 'sentinel.model.json' if group=='mobs' else 'saber.model.json'
                    model = read(ROOT/'examples'/filename)
                check_model(group,model)
                return model
            if action=='install':
                return install(self.root,q['text'])
            if action=='overview':
                return self.overview()
            if action=='status':
                return self.status()
            if action=='create':
                from factory import create
                require(isinstance(q['name'],str) and q['name'].strip(),'请输入项目名称')
                plain(self.projects/identifier(mid,True))
                return self.project(create(self.root,mid,q['name']))
            folder = self.folder(mid)
            if action=='load':
                return self.project(folder)
            if action=='preview':
                x = q['entry']
                identifier(x['id'])
                require(x.get('style','gem') in ('gem','candy','ingot') and
                        re.fullmatch('#[a-fA-F0-9]{6}',x.get('color','#52B7A4')),'样式或颜色无效')
                block = q.get('block',False)
                plain(folder/'textures'/(x['id']+'.png'))
                return image(paint(x,block) if q.get('default') else texture(folder,x,block))
            if action=='validate':
                validate(q['project'],mid)
                return True
            if action=='backups':
                return list_backups(folder)
            if action=='history':
                return self.builds(mid)
            if action in ('open','verify'):
                d = folder
                if 'run' in q:
                    require(re.fullmatch('r[0-9]+',q['run']),'无效的构建目录')
                    d = plain(self.root/'builds'/mid/q['run'])
                    require(d.is_dir(),'目录不存在')
                if action=='verify':
                    require(d!=folder,'缺少版本号')
                    return verify(d)
                if os.name=='nt':
                    os.startfile(d)
                return str(d)
            if action.startswith('mesh_'):
                from .mesh import dispatch
                require(self.job.get('state')!='running','请先等构建结束')
                require(digest(folder)==q.get('rev'),'项目已变化，请刷新')
                return dispatch(self, folder, q)
            require(action in ('save','build','check','restore'),'此操作不可用')
            require(digest(folder)==q.get('rev'),'磁盘文件已更改。请刷新工作台，再重新编辑。')
            if action=='check':
                p,files,plan = render(folder)
                assets,_ = inspect_assets(folder)
                checks = inspect_project(p,self.overview()['doctor'])
                checked = assets['state']=='checked'
                detail = (f"已校验清单中的 {assets['count']} 项素材来源、许可与摘要。" if checked else
                          f"外部 PNG 共 {assets['external_png']} 个，未提供 assets_manifest.json。发布前请确认授权。")
                if assets.get('converted_meshes'):
                    detail += f" 包含 {assets['converted_meshes']} 个转换模型，请一并确认模型、贴图及动作的授权。"
                checks.append(dict(level='ok' if checked or not (assets['external_png'] or assets.get('converted_meshes')) else 'warn',
                                   title='外部素材',detail=detail))
                return dict(files=len(files),tasks=len(plan['tasks']),fingerprint=plan['fingerprint'],checks=checks)
            require(self.job.get('state')!='running','构建进行中，请完成后再操作')
            if action=='restore':
                return self.write(folder,load_backup(folder,q.get('key')),None,None)
            if action=='save':
                p, key, value = q['project'], q.get('textureId'), q.get('png')
                png = None
                if key:
                    valid = {x['id'] for doc in [p,read(folder/'project.json')] for group in GEAR for x in doc.get(group,[])}
                    require(key in valid,'贴图目标与项目不匹配')
                if value is not None:
                    require(key and any(x['id']==key for group in GEAR for x in p.get(group,[])),'贴图目标不存在')
                    png = check_png(base64.b64decode(value,validate=True),key+'.png')
                return self.write(folder,p,key,png)
            mode = q['mode']
            require(mode in ('generate','build','test'),'无效的构建方式')
            plain(self.root/'builds'/mid)
            plain(self.root/'.work')
            plain(self.root/'.local')
            self.job = dict(state='running',mode=mode,mid=mid)
            self.current = None
            threading.Thread(target=self.run,args=(mid,mode,q.get('online') is True),daemon=False).start()
            return dict(self.job)
