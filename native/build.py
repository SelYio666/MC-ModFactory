"""Rebuild the bundled Windows x64 Bullet adapter using Zig 0.13 and PyBullet's source archive."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

ROOT=Path(__file__).resolve().parent
SOURCE_SHA='042879db8d101ac7590dee475fc6aded508b85fe1273fdbbfde1d88bd200e14f'
units=['btLinearMathAll','btBulletCollisionAll','btBulletDynamicsAll']
units.extend('BulletSoftBody/'+n for n in ('btDefaultSoftBodySolver','btSoftBody','btSoftBodyHelpers',
    'btSoftBodyConcaveCollisionAlgorithm','btSoftBodyRigidBodyCollisionConfiguration',
    'btSoftRigidCollisionAlgorithm','btSoftRigidDynamicsWorld','btSoftSoftCollisionAlgorithm','poly34'))

def build(zig, src, out, tmp, engine_only=False):
    root=tmp.resolve()
    root.mkdir(parents=True,exist_ok=True)
    os.environ['ZIG_GLOBAL_CACHE_DIR']=str(root/'cache')
    os.environ['ZIG_LOCAL_CACHE_DIR']=str(root/'local')
    common=[str(zig),'c++','-target','x86_64-windows-gnu','-std=c++17','-O2','-DNDEBUG','-fno-sanitize=all','-ffile-prefix-map='+str(src)+'/=bullet/','-ffile-prefix-map='+str(ROOT)+'/=native/','-g0','-w','-I',str(src)]
    objs=[]
    for name in units+([] if engine_only else ['Bridge']):
        bridge=name=='Bridge'
        source=(ROOT if bridge else src)/(name+'.cpp')
        obj=root/(source.stem+'.o')
        objs.append(str(obj))
        if not bridge and obj.exists() and obj.stat().st_mtime>=source.stat().st_mtime:
            continue
        print('Compiling',name,flush=True)
        subprocess.run([*common,'-c',str(source),'-o',str(obj)],cwd=root,check=True)
    if not engine_only:
        subprocess.run([*common,'-shared','-s',*objs,'-o',str(root/'factorybullet.dll')],cwd=root,check=True)
        binary=(root/'factorybullet.dll').read_bytes()
        out.write_bytes(binary)
        print(hashlib.sha256(binary).hexdigest(),out)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--zig',default='zig')
    parser.add_argument('--out',type=Path,default=ROOT/'factorybullet.dll')
    args=parser.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest()!=SOURCE_SHA:
        parser.error('Expected pybullet-3.2.7.tar.gz')
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        with tarfile.open(args.archive,'r:gz') as archive:
            for f in archive:
                if f.isfile() and f.name.startswith('pybullet-3.2.7/src/'):
                    archive.extract(f,tmp,filter='data')
        build(args.zig,tmp/'pybullet-3.2.7/src',args.out,tmp)
