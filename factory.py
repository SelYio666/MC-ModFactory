"""MC-ModFactory 2.7 | Python 3.11+"""
import argparse
import os
import subprocess
import time
import uuid
import zipfile
import zlib
from pathlib import Path

from core.build import ROOT, environment, produce, verify
from core.neoforge import pretty, render
from core.schema import CATALOG, identifier, read, validate, require

ERRORS = (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile, zlib.error)


def create(root, mid, name=None):
    identifier(mid,True)
    p = dict(id=mid, name=name or mid, version='1.0.0', license='All Rights Reserved',
             items=[dict(id='crystal',name='晶石',en='Crystal',color='#2CB8A8',style='gem')],
             blocks=[dict(id='lamp',name='晶石灯',en='Crystal Lamp',color='#279E96',light=12)],
             recipes=[
                 dict(id='crystal', type='smelting',ingredient='minecraft:quartz',result='crystal'),
                 dict(id='lamp',type='shaped',pattern=['CC','CC'],key={'C':'crystal'},result='lamp')])
    validate(p,mid)
    folder = root/'projects'/mid
    require(not folder.exists(), f'{mid} 已存在，请换一个项目 ID')
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'textures').mkdir()
    (folder/'project.json').write_bytes(pretty(p))
    print('已新建',folder/'project.json')
    return folder


def projects():
    return sorted(d.name for d in (ROOT/'projects').iterdir() if (d/'project.json').is_file())


def ask(prompt, default=''):
    v = input(prompt + (f' [{default}]' if default else '') + ' > ').strip()
    return v or default


def append_entry(folder):
    path = folder/'project.json'
    old = path.read_bytes()
    p = read(path)
    validate(p,folder.name)
    what = ask('1 物品   2 食物   3 方块   4 无序合成   5 熔炼与烹饪   6 有序合成   0 返回')
    if what == '0':
        return
    require(what in ('1','2','3','4','5','6'), '无效选项')
    entry = {'id':identifier(ask('新条目 ID'))}
    if what in ('1','2','3'):
        group = 'blocks' if what == '3' else 'items'
        entry.update(name=ask('显示名称'),color=ask('颜色','#37BAA1'))
        if what == '3':
            entry['light'] = int(ask('亮度 0 到 15','0'))
        else:
            entry['style'] = ask('样式 gem / candy / ingot', 'candy' if what == '2' else 'gem')
        if what == '2':
            entry['food'] = dict(nutrition=int(ask('饥饿值恢复量','4')),saturation=float(ask('饱和度系数','0.4')))
    else:
        group = 'recipes'
        print('项目物品与方块', ', '.join(v['id'] for v in p['items']+p['blocks']))
        entry['result'] = ask('产物 ID')
        if what == '4':
            entry.update(type='shapeless',ingredients=ask('空格分隔材料，例如 minecraft:sugar crystal').split(),
                         count=int(ask('产物数量','1')))
        elif what == '6':
            rows = ask('用 / 分隔各行，点号表示空位，例如 AA/A.').replace('.', ' ').split('/')
            keys = {c: ask(f'{c} 代表的材料 ID') for c in sorted(set(''.join(rows)) - {' '})}
            entry.update(type='shaped',pattern=rows,key=keys,count=int(ask('产物数量','1')))
        else:
            method = ask('1 熔炉   2 高炉   3 烟熏炉   4 营火','1')
            modes = {'1':('smelting',200),'2':('blasting',100),'3':('smoking',100),'4':('campfire_cooking',600)}
            require(method in modes, '无效选项')
            kind,ticks = modes[method]
            entry.update(type=kind,ingredient=ask('材料，例如 minecraft:quartz'),
                         time=int(ask('耗时，单位为游戏刻',str(ticks))),xp=float(ask('经验','0')))
    p[group].append(entry)
    validate(p,folder.name)
    print(pretty(entry).decode('utf8'))
    if ask('写入项目？输入 y 确认','n').lower() != 'y':
        return
    backups = folder/'history'
    backups.mkdir(exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
    backup = backups/(stamp+'.json')
    require(path.read_bytes() == old, '项目被其他程序修改，请重新操作')
    backup.write_bytes(old)
    temp = folder/(stamp+'.tmp')
    temp.write_bytes(pretty(p))
    temp.replace(path)
    print('已保存，原配置备份于',backup)


def run(action,mid,online=False):
    folder = ROOT/'projects'/identifier(mid,True)
    if not CATALOG.is_file():
        print('尚无本地原版物品索引，仅检查原版材料的 ID 格式。成功运行 test 后会自动补全索引。')
    if action in ('check','plan'):
        p,_,plan = render(folder)
        print(f'{p["name"]}  /  {p["version"]}    物品 {len(p["items"])}    方块 {len(p["blocks"])}    配方 {len(p["recipes"])}')
        print('武器',len(p.get('weapons',[])), '护甲',len(p.get('armor',[])), '生物',len(p.get('mobs',[])))
        print('检查通过，计划指纹',plan['fingerprint'])
        if action == 'plan':
            by_id = {t['id']: t for t in plan['tasks']}
            for step in plan['order']:
                task = by_id[step]
                print(' ',step,' <- ', ', '.join(task['deps']) or '起点')
        return
    out = produce(ROOT,mid,action,online)
    report = verify(out)
    print('完整源码',out/'source')
    if 'jar' in report:
        print('成品 JAR',out/report['jar'])
        print('SHA-256',report['sha256'])
        print('GameTest 已通过' if action=='test' else '本次未运行 GameTest')


def doctor():
    gradle, env = environment(ROOT,inspect=True)
    print('JDK 21', env['JAVA_HOME'])
    print('Gradle', gradle)
    print('缓存路径',env.get('GRADLE_USER_HOME') or Path.home()/'.gradle')
    print('物品索引', '已就绪' if CATALOG.is_file() else '待首次测试生成')
    try:
        environment(ROOT)
        print('Java 与构建工具就绪，离线依赖仍需通过实际编译验证。')
    except ValueError as err:
        print(err)


def setup(online):
    doctor()
    print('初始化将编译示例并检测游戏注册表。首次联网下载可能需要较长时间。')
    run('test','sunmint',online)


def wizard():
    try:
        doctor()
    except ERRORS as ex:
        print(ex)
        print('JDK 21 下载参考 https://adoptium.net/temurin/releases/?version=21')
        raw = ask('输入已有 JDK 21 的根目录，直接回车返回').strip('"')
        if not raw:
            return
        require(not os.getenv('FACTORY_WORKSHOP'),'请先检查当前终端的 FACTORY_WORKSHOP 设置')
        cfg = ROOT/'local.json'
        if cfg.exists():
            print('已有本机配置，修改时请自行保留原内容',cfg)
            return
        with cfg.open('xb') as handle:
            handle.write(pretty(dict(jdk=str(Path(raw).expanduser().resolve()))))
        try:
            doctor()
        except Exception:
            cfg.unlink()
            raise
    print('首次联网会从 Gradle、NeoForge 和游戏依赖仓库下载所需文件。')
    pick = ask('1 联网初始化   2 离线验证   0 返回','0')
    if pick in ('1','2'):
        run('test','sunmint',pick=='1')


def desktop(path,edit=False):
    if os.name == 'nt':
        if edit:
            subprocess.Popen(['notepad.exe',str(path)])
        else:
            os.startfile(path)
    else:
        print('请打开',path)


def menu():
    while True:
        try:
            print('\nMC-ModFactory V2.8     Minecraft 1.21.1  /  NeoForge 21.1.268')
            names = projects()
            print('项目  ' + '   '.join(names))
            print('1 新建项目   2 添加内容   3 编辑配置   4 检查项目   5 生成源码')
            print('6 编译 JAR   7 编译并测试   8 打开构建目录   9 环境与首次安装   0 退出')
            n = ask('选择')
            if n == '0':
                return
            if n == '1':
                create(ROOT,ask('项目 ID，例如 tealcraft'),ask('模组名称'))
                continue
            if n == '9':
                wizard()
                continue
            require(n in list('2345678'), '无效选项')
            mid = identifier(ask('项目 ID', names[0] if len(names)==1 else ''),True)
            require(mid in names,'项目不存在')
            folder = ROOT/'projects'/mid
            if n == '2':
                append_entry(folder)
            elif n == '3':
                desktop(folder/'project.json',edit=True)
            elif n == '8':
                out = ROOT/'builds'/mid
                require(out.is_dir(),'尚无构建记录')
                desktop(out)
            else:
                run({'4':'check','5':'generate','6':'build','7':'test'}[n],mid)
        except ERRORS as ex:
            print('未完成 |',ex)


def main():
    ap = argparse.ArgumentParser(description='MC-ModFactory V2.8 · NeoForge 1.21.1')
    sub = ap.add_subparsers(dest='cmd')
    sub.add_parser('menu',help='中文菜单')
    sub.add_parser('doctor',help='检查环境')
    init = sub.add_parser('setup',help='初始化示例工程及本地物品索引')
    init.add_argument('--online',action='store_true',help='允许下载首次编译所需依赖')
    mesh = sub.add_parser('mesh',help='转换 PMX/VMD 并绑定玩家角色')
    mesh.add_argument('id')
    mesh.add_argument('role')
    mesh.add_argument('files',type=Path,nargs='*')
    mesh.add_argument('--height',type=float,default=1.8)
    mesh.add_argument('--clip',default='idle')
    mesh.add_argument('--model',help='包内 PMX 路径')
    mesh.add_argument('--motion',help='包内 VMD 路径')
    mesh.add_argument('--aliases',type=Path,help='骨骼名称映射 JSON')
    which = mesh.add_mutually_exclusive_group()
    which.add_argument('--static',action='store_true',help='仅转换 PMX，忽略包内 VMD')
    which.add_argument('--motion-only',action='store_true',help='仅替换已绑定模型的指定动作')
    mesh.add_argument('--demo',action='store_true',help='原创星芽演示')
    mesh.add_argument('--repair-textures', action='store_true', help='尝试恢复包内贴图，完全缺图时保留材质色')
    mesh.add_argument('--texture-map', type=Path, help='原贴图引用到包内路径的 JSON 映射')
    mesh.add_argument('--fallback',action='store_true',help='缺图时保留材质色')
    mesh.add_argument('--engine',choices=('bullet','java'),help='Bullet 原生引擎或 Java 后备模拟')
    mesh.add_argument('--terrain',action=argparse.BooleanOptionalAction,default=None,help='Minecraft 地形碰撞')
    mesh.add_argument('--iterations',type=int,help='Bullet 约束迭代次数 4–48')
    mesh.add_argument('--physics',choices=('full','rigid','off'),help='完整、仅刚体或关闭物理')
    mesh.add_argument('--cloth',type=int,help='按材质序号自动建立固定上边缘的布料，从 0 开始')
    mesh.add_argument('--ik',action=argparse.BooleanOptionalAction,default=None)
    mesh.add_argument('--expressions',action=argparse.BooleanOptionalAction,default=None)
    mesh.add_argument('--apply',action='store_true',help='确认保存')
    sub.add_parser('list',help='列出项目')
    new = sub.add_parser('new',help='新建项目')
    new.add_argument('id')
    new.add_argument('--name')
    sub.add_parser('verify',help='核对一次构建').add_argument('folder',type=Path)
    for name,help_ in [('check','检查配置'),('plan','查看工单'),('generate','导出源码'),('build','编译 JAR'),('test','编译并执行 GameTest')]:
        parser = sub.add_parser(name,help=help_)
        parser.add_argument('id')
        if name in ('build','test'):
            parser.add_argument('--online',action='store_true',help='允许 Gradle 下载缺失的依赖')
    a = ap.parse_args()
    if a.cmd in ('menu',None):
        menu()
    elif a.cmd=='mesh':
        from core.mesh import cli
        cli(ROOT,a)
    elif a.cmd=='setup':
        setup(a.online)
    elif a.cmd=='list':
        print('\n'.join(projects()))
    elif a.cmd=='doctor':
        doctor()
    elif a.cmd=='new':
        create(ROOT,a.id,a.name)
    elif a.cmd=='verify':
        report = verify(a.folder)
        print('校验通过',report['id'],report.get('sha256','仅源码'))
    else:
        run(a.cmd,a.id,getattr(a,'online',False))


if __name__ == '__main__':
    try:
        main()
    except ERRORS as ex:
        raise SystemExit(f'未完成 | {ex}')
    except (KeyboardInterrupt,EOFError):
        raise SystemExit(130)
