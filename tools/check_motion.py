"""Compile and run the standalone MMD numerical checks with JDK 21 and JOML."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.toolchain import environment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jna',type=Path,help='Path to jna-5.14.0.jar')
    parser.add_argument('--joml',type=Path,help='Path to joml-1.10.5.jar')
    args = parser.parse_args()
    _,env = environment(ROOT,inspect=True)
    java = Path(env['JAVA_HOME'])/'bin'
    cache = Path(env.get('GRADLE_USER_HOME') or Path.home()/'.gradle')
    library = cache/'caches/modules-2/files-2.1/org.joml/joml/1.10.5'
    joml = args.joml or next(library.glob('*/joml-1.10.5.jar'),None)
    if joml is None or not joml.is_file():
        parser.error('Build a NeoForge project first or supply --joml.')
    jna=args.jna or next((cache/'caches/modules-2/files-2.1/net.java.dev.jna/jna/5.14.0').glob('*/jna-5.14.0.jar'),None)
    if jna is None or not jna.is_file():
        parser.error('Supply --jna or build the NeoForge example first.')
    joml = str(joml.resolve())+os.pathsep+str(jna.resolve())
    from core.native_lib import checked_binary
    binary,digest=checked_binary(ROOT)
    tests = sorted((ROOT/'tests/motion').glob('*Check.java'))
    templates = ['Dynamics','Cloth','Ik','Skinning','Morph','Terrain','Soft','Bullet']
    files = [ROOT/f'templates/Factory{kind}.java' for kind in templates]
    if len(tests)<4:
        parser.error('Missing Java checks.')
    with tempfile.TemporaryDirectory() as folder:
        for source in files+tests:
            text = source.read_text('utf8').replace('@ID@','sunmint').replace('@BULLET_HASH@',digest)
            (Path(folder)/source.name).write_text(text,encoding='utf8')
        subprocess.run([java/'javac','-encoding','UTF-8','-proc:none','-cp',joml,
                        '-d','.',*[p.name for p in files+tests]],cwd=folder,check=True,env=env)
        (Path(folder)/'factory/mod_sunmint/factorybullet.dll').write_bytes(binary)
        for source in tests:
            subprocess.run([java/'java','-ea','-cp','.'+os.pathsep+joml,'factory.mod_sunmint.'+source.stem],
                           cwd=folder,check=True,env=env)


if __name__=='__main__':
    main()
