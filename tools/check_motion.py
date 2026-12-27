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
    parser.add_argument('--joml',type=Path,help='Path to joml-1.10.5.jar')
    args = parser.parse_args()
    _,env = environment(ROOT,inspect=True)
    java = Path(env['JAVA_HOME'])/'bin'
    cache = Path(env.get('GRADLE_USER_HOME') or Path.home()/'.gradle')
    library = cache/'caches/modules-2/files-2.1/org.joml/joml/1.10.5'
    joml = args.joml or next(library.glob('*/joml-1.10.5.jar'),None)
    if joml is None or not joml.is_file():
        parser.error('Build a NeoForge project first or supply --joml.')
    joml = str(joml.resolve())
    tests = sorted((ROOT/'tests/motion').glob('*Check.java'))
    templates = ['Dynamics','Cloth','Ik','Skinning','Morph']
    files = [ROOT/f'templates/Factory{kind}.java' for kind in templates]
    if len(tests)<4:
        parser.error('Missing Java checks.')
    with tempfile.TemporaryDirectory() as folder:
        for source in files+tests:
            text = source.read_text('utf8').replace('@ID@','sunmint')
            (Path(folder)/source.name).write_text(text,encoding='utf8')
        subprocess.run([java/'javac','-encoding','UTF-8','-proc:none','-cp',joml,
                        '-d','.',*[p.name for p in files+tests]],cwd=folder,check=True,env=env)
        for source in tests:
            subprocess.run([java/'java','-ea','-cp','.'+os.pathsep+joml,'factory.mod_sunmint.'+source.stem],
                           cwd=folder,check=True,env=env)


if __name__=='__main__':
    main()
