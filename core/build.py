"""Build in a disposable directory. Publish only verified archives."""
import json
import re
import uuid
from .toolchain import environment
import subprocess
import tempfile
import zipfile
from pathlib import Path

from .neoforge import pretty, render, sha, write_source
from .schema import identifier, read, require, unique
from toolchain.tools import asset_pack, gametest_report as gt

ROOT = Path(__file__).resolve().parents[1]
VERSION = '2.5.0'
GAMECHECK = 'GAME_TEST_REPORT.json'
RECEIPT = 'RELEASE_RECEIPT.json'
MANIFEST = 'assets_manifest.json'


def inspect_assets(folder):
    """Check external textures if a licence manifest is supplied. Keep its exact bytes."""
    folder = Path(folder).resolve()
    manifest_path = folder/MANIFEST
    textures = folder/'textures'
    require(textures.resolve()==textures and manifest_path.resolve()==manifest_path,
            '素材清单和贴图目录不能使用链接')
    pngs = {f for f in textures.glob('*') if f.suffix.lower()=='.png'}
    require(all(f.is_file() and f.resolve()==f for f in pngs), '项目贴图必须是普通文件')
    summary = dict(state='undeclared', external_png=len(pngs), count=0)
    config = folder/'project.json'
    roles = read(config).get('characters', []) if config.is_file() else []
    refs = [role['mesh'] for role in roles if 'mesh' in role]
    if refs:
        summary['converted_meshes'] = len(refs)
    if not manifest_path.exists():
        return summary, None
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique)
    require(isinstance(manifest,dict) and isinstance(manifest.get('allowed_licenses'),list)
            and all(isinstance(x,str) and x.strip() for x in manifest['allowed_licenses'])
            and isinstance(manifest.get('assets'),list)
            and all(isinstance(a,dict) and isinstance(a.get('license'),str)
                    for a in manifest['assets']), '素材清单的许可或素材列表无效')
    items = asset_pack.check(folder,manifest)
    for item in items:
        require(item['license'].strip().lower() not in {'authorized_local_only','private','unknown'},
                f"素材许可不允许分发 {item['path']}")
    missing = sorted(f.name for f in pngs - {a['file'] for a in items})
    require(not missing, '素材清单缺少外部 PNG '+', '.join(missing))
    for digest in refs:
        require(any(a['path']==f'meshes/{digest}.zip' and a['sha256']==digest for a in items),
                f'素材清单缺少转换模型 meshes/{digest}.zip')
    summary.update(state='checked', count=len(items), sha256=sha(raw))
    return summary, raw


def _verify_game(out, mid):
    """Accept only the log next to this build, even when verifying a copied directory."""
    gamecheck = out/GAMECHECK
    log = out/'gradle.log'
    require(gamecheck.resolve()==out.resolve()/GAMECHECK and log.resolve()==out.resolve()/log.name,
            'GameTest 证据不能使用链接')
    document = read(gamecheck)
    sources = document.get('sources') if isinstance(document,dict) else None
    require(isinstance(sources,list) and len(sources)==1 and isinstance(sources[0],dict)
            and sources[0].get('path')==log.name, 'GameTest 报告未绑定本次构建日志')
    gt.verify_pass(gamecheck)
    text = log.read_text('utf8',errors='replace')
    require(f'FACTORY_GAME_PASS {mid}' in text.splitlines() and 'All 1 required tests passed' in text
            and '/ERROR]' not in text, f'游戏测试未完整通过，请查看 {log}')


def _receipt(out, report):
    """Snapshot technical checks only. This is neither a signature nor licence approval."""
    paths = [report['jar'], 'plan.json', 'source/factory-project.json', GAMECHECK, 'gradle.log']
    if report['assets']['state']=='checked':
        paths.append(MANIFEST)
    if report.get('production'):
        paths.append('PRODUCTION.json')
        require(sha((out/'PRODUCTION.json').read_bytes())==report['production'] and
                read(out/'PRODUCTION.json')['project']==sha((out/'source/factory-project.json').read_bytes()),
                '生产记录与当前项目不一致')
    artifacts = {name:sha((out/name).read_bytes()) for name in paths}
    require(artifacts[report['jar']]==report['sha256'], '成品在核验期间已变化')
    require(artifacts.get(MANIFEST)==report['assets'].get('sha256'), '素材清单快照已变化')
    return pretty(dict(schema='mc-modfactory.build-receipt.v1',scope='technical-only',
                       factory=report['factory'],id=report['id'],version=report['version'],
                       minecraft=report['minecraft'],neoforge=report['neoforge'],
                       plan=report['plan'],assets=report['assets'],artifacts=artifacts))


def check_jar(path, mid, files):
    prefix = 'src/main/resources/'
    with zipfile.ZipFile(path) as jar:
        names = jar.namelist()
        require(len(names) == len(set(names)) and jar.testzip() is None, 'JAR 内容重复或损坏')
        require(f'factory/mod_{mid}/FactoryMod.class' in names and not any('FactorySmoke' in n for n in names),
                '入口类缺失或包含测试类')
        for k,content in files.items():
            if k.startswith(prefix):
                dest = k[len(prefix):]
                require(dest in names and jar.read(dest) == content, f'JAR 资源缺失或不一致 {dest}')


def allocate(base):
    base.mkdir(exist_ok=True,parents=True)
    n = max((int(d.name[1:]) for d in base.iterdir() if re.fullmatch(r'r[0-9]+',d.name)),default=0)
    while True:
        n += 1
        out = base / f'r{n:03d}'
        try:
            out.mkdir()
            return out
        except FileExistsError:
            continue


def compile_java(root, out, files, p, smoke, online):
    gradle,env = environment(root,online=online)
    mid = p['id']
    name = f'{mid}-{p["version"]}.jar'
    args = [gradle,'--max-workers=2','--no-configuration-cache','--console=plain']
    if not online:
        args.append('--offline')
    args.append('build')
    if smoke:
        args.extend(['-PfactoryTest','runGameTestServer'])
    scratch = root / '.work'
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='job-',dir=scratch) as tmp:
        wd = Path(tmp)
        write_source(wd, files)
        (wd/'run').mkdir()
        (wd/'run/server.properties').write_text('server-ip=127.0.0.1\n',encoding='ascii')
        log = out/'gradle.log'
        print('Gradle 编译' + ('及无界面 GameTest' if smoke else '') + '，日志见 ' + str(log),flush=True)
        before = gt.snapshot_inputs([log]) if smoke else None
        with log.open('xb') as stream:
            proc = subprocess.run(args,cwd=wd,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=4500 if online else 900)
        if smoke:
            try:
                gt.write_run_report([log],out/GAMECHECK,command=args,returncode=proc.returncode,before=before)
            except gt.GameTestReportError:
                if not proc.returncode:
                    raise
                # Early compilation errors may contain no GameTest summary.
        if proc.returncode:
            text = log.read_text('utf8',errors='replace')
            raise ValueError(f'Gradle 失败，详见 {log}\n'+text[-1200:])
        if smoke:
            _verify_game(out,mid)
            catalog = (wd/'run'/'factory-items.txt').read_text('utf8').splitlines()
            require('stone' in catalog and 'sugar' in catalog and len(catalog)>1000, '未得到完整的物品索引')
            cache = root/'.local'
            cache.mkdir(exist_ok=True)
            tmpfile = cache/(uuid.uuid4().hex+'.tmp')
            tmpfile.write_text('\n'.join(sorted(set(catalog)))+'\n',encoding='ascii')
            tmpfile.replace(cache/'items-1.21.1.txt')
        jar = wd/'build'/'libs'/name
        check_jar(jar,mid,files)
        binary = jar.read_bytes()
    (out/name).write_bytes(binary)
    return {'jar':name,'sha256':sha(binary),'game_test':'passed' if smoke else 'skipped'}


def produce(root, mid, mode='build', online=False, on_start=None):
    identifier(mid,True)
    require(mode in ('generate','build','test'), '无效操作')
    folder = root/'projects'/mid
    assets,manifest = inspect_assets(folder)
    p,files,plan = render(folder)
    if manifest is not None:
        require(inspect_assets(folder)==(assets,manifest),'生成工程时素材清单或贴图已变化')
    out = allocate(root/'builds'/mid)
    if on_start:
        on_start(out)
    print('输出目录',out,flush=True)
    report = dict(factory=VERSION,id=mid,version=p['version'],minecraft='1.21.1',neoforge='21.1.268',assets=assets,
                  mode=mode,plan=plan['fingerprint'],counts={k:len(p.get(k,[])) for k in ('items','blocks','weapons','armor','mobs','characters','recipes')})
    try:
        write_source(out/'source',files)
        (out/'plan.json').write_bytes(pretty(plan))
        if manifest is not None:
            (out/MANIFEST).write_bytes(manifest)
        key = sha(files['factory-project.json'])
        record = Path(root).resolve()/'.local'/'production'/mid/(key+'.approved')
        if record.is_file():
            require(record.resolve()==record,'生产记录不是普通文件')
            raw = record.read_bytes()
            require(json.loads(raw).get('project')==key,'生产记录不匹配')
            (out/'PRODUCTION.json').write_bytes(raw)
            report['production']=sha(raw)
        if mode != 'generate':
            report.update(compile_java(root,out,files,p,mode=='test',online))
        if mode == 'test':
            receipt = _receipt(out,report)
            (out/RECEIPT).write_bytes(receipt)
            report.update(receipt=RECEIPT,receipt_sha256=sha(receipt),gamecheck=GAMECHECK)
        report['state'] = 'success'
    except Exception as e:
        report.update(state='failed',error=str(e))
        raise
    finally:
        (out/'report.json').write_bytes(pretty(report))
    return out


def verify(out):
    report = read(out/'report.json')
    require(report['state'] == 'success', '该构建未成功')
    require(report['mode'] in ('generate','build','test'), '构建模式无效')
    if report['mode']!='test':
        require(report.get('game_test')!='passed' and 'receipt' not in report
                and not (out/RECEIPT).exists(), '非测试构建不能含有通过回执')
    plan = read(out/'plan.json')
    mid = identifier(report['id'],True)
    from .plan import parse_tickets, plan_fingerprint
    tasks = parse_tickets(plan['tasks'])
    require(report['plan'] == plan['fingerprint'] == plan_fingerprint(tasks)
            and plan['order'] == [t.id for t in tasks], '工单计划发生变化')
    src = out/'source'
    files = {f.relative_to(src).as_posix():f.read_bytes() for f in src.rglob('*') if f.is_file()}
    require({k:sha(v) for k,v in files.items()} == plan['files'], '工程文件已变化')
    if report['mode'] != 'generate':
        name = report['jar']
        require(re.fullmatch(re.escape(mid)+r'-\d+\.\d+\.\d+\.jar', name), 'JAR 名称不符')
        jar = out/name
        require(sha(jar.read_bytes()) == report['sha256'], 'JAR 校验失败')
        check_jar(jar,mid,files)
    if report['mode']=='test':
        require(report.get('game_test')=='passed' and report.get('receipt')==RECEIPT
                and report.get('gamecheck')==GAMECHECK, '该构建缺少测试回执，请重新构建并测试')
        receipt = (out/RECEIPT).read_bytes()
        require(sha(receipt)==report.get('receipt_sha256') and receipt==_receipt(out,report),
                '构建回执或关联文件已变化')
        _verify_game(out,mid)
    return report
