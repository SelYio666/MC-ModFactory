"""Create an allowlisted, reproducible source ZIP. No upload or network operations."""
import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.toolchain import wrapper_files
from core.schema import require

NAME = 'MC-ModFactory-3.0.0'
FILES = ROOT/'tools'/'release-files.txt'


def collect():
    wrapper_files()
    files = {}
    for name in FILES.read_text('utf8').splitlines():
        rel = PurePosixPath(name)
        require(name and name == rel.as_posix() and not rel.is_absolute()
                and '..' not in rel.parts and '\\' not in name and ':' not in name, name)
        require(not set(rel.parts) & {'.git','.local','.work','builds','local.json','dist','history','__pycache__'}
                and not name.endswith(('.log','.zip','.pyc','.hprof','.env')), name)
        require(not name.startswith('projects/') or name in ('projects/sunmint/project.json','projects/pinegrove/project.json'), name)
        require(name not in files, 'duplicate path '+name)
        f = ROOT/name
        require(f.resolve()==f and f.is_file(), 'missing or linked file '+name)
        raw = f.read_bytes()
        if name=='native/factorybullet.dll':
            from core.native_lib import checked_binary
            checked_binary(ROOT)
        elif name != 'gradle/wrapper/gradle-wrapper.jar':
            text = raw.decode('utf8').replace('\r\n','\n')
            require(not re.search(r'(?i)([a-z]:[\\/]((c-migrated[\\/])?users|documents and settings)[\\/]|/(home|Users)/[^/ ]+/|-{5}BEGIN [A-Z0-9 ]*PRIVATE KEY-{5}|gh[pousr]_[a-z0-9]{30,})',text), 'review '+name)
            if name.endswith(('.bat','.cmd')):
                text = text.replace('\n','\r\n')
            raw = text.encode('utf8')
        files[name] = raw
    require({'一键安装.cmd','tools/install.ps1','INSTALL.md','core/wizard.py','ui/wizard.css',
             'ui/shell.css','ui/command.js','ui/forge.svg','ui/wizard.js','ui/autopilot.js','core/autopilot.py',
             'tests/test_wizard30.py','tests/test_install30.py','tests/test_kimi30.py','tests/test_autopilot30.py',
             'LICENSE','factory.py','README.md','gradlew','tools/release-files.txt',
             'projects/sunmint/project.json','core/extensions.py','core/pixels.py','ui/gear.js',
             'templates/FactoryMobs.java','templates/FactoryGear.java','templates/FactoryMobClient.java',
             'templates/FactorySmokeGear.java','PLUGINS.md','examples/aurora.json',
             'templates/FactoryRig.java','templates/FactorySkill.java','templates/FactoryMotion.java',
             'templates/FactorySmokeSkill.java','core/models.py','ui/studio.js','ui/viewport.js','ui/studio.css',
             'core/live_preview.py','core/preview_native.py','ui/physics.js','core/mmd_match.py',
             'core/texture_resolver.py','native/Sweep.hpp','native/check_fast.py',
             'core/native_lib.py','native/Bridge.cpp','native/Joints.hpp','native/Cloth.hpp','native/build.py','native/check_native.py','native/check_cloth.py','native/README.md',
             'native/factorybullet.dll','native/factorybullet.sha256','templates/FactoryBullet.java',
             'templates/FactoryGround.java','templates/FactoryTerrain.java','templates/FactorySoft.java',
             'licenses/Bullet.txt','licenses/libcxx.txt','licenses/libcxxabi.txt','licenses/libunwind.txt','licenses/mingw.txt',
             'core/mmd.py','core/mmd_sections.py','tests/test_dynamics.py','tests/test_mmd_sections.py',
             'templates/FactoryDynamics.java','templates/FactoryCloth.java','templates/FactoryIk.java',
             'templates/FactorySkinning.java','templates/FactoryMorph.java','tools/check_motion.py',
             'tests/motion/IkCheck.java','tests/motion/SkinningCheck.java','tests/motion/DynamicsCheck.java',
             'tests/motion/AdvancedCheck.java','tests/motion/BulletCheck.java','tests/motion/SoftCheck.java','tests/motion/TerrainCheck.java','tests/test_bullet.py','tools/lan/Check-Run.ps1','tools/lan/Prepare-Server.ps1','tools/lan/README.md',
             'MESH.md','core/mesh.py','core/pmx_mesh.py','core/starbud.py','core/texture_resolver.py',
             'core/vmd_motion.py','templates/FactoryMesh.java','tests/test_pmx_mesh.py','tests/test_mesh.py',
             'ui/preview_ik.js','ui/preview_skin.js','ui/renderer.js',
             'ui/mesh.js','ui/mesh.css','core/roles.py','templates/FactoryRoles.java','templates/FactoryRoleClient.java',
             'templates/FactorySkinMixin.java','templates/FactoryPoseMixin.java','templates/FactorySmokeRoles.java',
             'examples/tide.character.json','examples/ember.character.json','ui/hero.js',
             'ui/hero.css','tests/test_roles.py','CHARACTERS.md',
             'RELAY.md','templates/FactoryAvatar.java','templates/FactoryRelay.java',
             'ui/relay.js','examples/mariner.model.json','tests/test_relay.py',
             'core/ai_gear.py','core/ai_motion.py','core/ai_roles.py',
             'core/ai_inputs.py','core/ai_studio.py','core/ai_logs.py',
             'core/recovery.py','core/preflight.py','ui/home.js','ui/home.css','tests/test_recovery.py','tests/test_beta.py',
             'PRODUCTION.md','toolchain/LICENSE','ui/production.js','ui/production.css','core/production.py',
             'toolchain/tools/pmx_reader.py','toolchain/tools/vmd_reader.py','toolchain/tools/toolchain_plan.py',
             'toolchain/tools/gametest_report.py','toolchain/tools/export_pack.py','tests/test_production.py',
             'core/foreman.py','ui/ai.js','ui/ai.css',
             'tests/test_ai_inputs.py','tests/test_ai_studio.py','projects/pinegrove/project.json',
             'AI.md',
             'ADVANCED.md','core/sheets.py','examples/firewing.bbmodel','examples/solstice.bbmodel',
             'examples/solstice.plugin.json','templates/FactoryActions.java','templates/FactoryKeys.java',
             'templates/FactorySmokeActions.java','tests/test_advanced.py','ui/actions.js',
             'ARTS.md','core/arts.py','core/uv.py','ui/arts.js','ui/arts.css','tests/test_arts.py',
             'templates/FactoryArts.java','templates/FactorySmokeArts.java','examples/aurora.arts.json',
             'examples/prism.plugin.json','examples/prismblade.bbmodel','examples/prismwing.bbmodel',
             'INTERCHANGE.md','core/interchange.py','ui/combat.js','templates/FactorySwing.java',
             'templates/FactoryCombo.java','templates/FactoryArmMixin.java','templates/FactorySmokeCombo.java',
             'examples/cascade.combo.json','examples/windbell.bbmodel','examples/windbell.animation.json',
             'examples/windbell.geo.json','examples/windbell.plugin.json','examples/skyblade.bbmodel',
             'MODELING.md','examples/saber.model.json','examples/sentinel.model.json','examples/foundry.json',
             *(f'plugins/{k}/plugin.json' for k in ('armory','outfit','bestiary')),*wrapper_files()} <= files.keys(), 'incomplete manifest')
    return files


def package(dest, files):
    dest.mkdir(exist_ok=True,parents=True)
    path = dest/(NAME+'.zip')
    checksum = path.with_suffix('.zip.sha256')
    require(not path.exists() and not checksum.exists(), 'destination exists, choose a new --out directory')
    with zipfile.ZipFile(path,'x') as z:
        for name,content in sorted(files.items()):
            entry = zipfile.ZipInfo(NAME+'/'+name, (2026,1,1,0,0,0))
            entry.create_system = 3
            entry.external_attr = (0o100755 if name=='gradlew' else 0o100644) << 16
            z.writestr(entry,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None and len(z.namelist())==len(files), 'ZIP check failed')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    checksum.write_text(digest+'  '+path.name+'\n',encoding='ascii')
    return path


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--out',type=Path,default=ROOT/'dist')
    args = parser.parse_args()
    files = collect()
    print('Checked',len(files),'source files')
    if not args.check:
        print(package(args.out,files))
