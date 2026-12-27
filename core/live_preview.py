"""Local native preview. Never accept rigid or soft-body definitions from a frame."""
import json
import os
from pathlib import Path
import platform
import secrets
import subprocess
import sys
import threading
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from core.schema import require
else:
    from .schema import require

ROOT = Path(__file__).resolve().parents[1]


# Coordinates are in blocks, matching the converted mesh. The same boxes feed
# Bullet and the viewport. Never accept geometry from a frame request.
_FLOOR = [-128,-8,-128,128,0,128]
TERRAINS = {
    'flat': [_FLOOR],
    'slab': [_FLOOR, [-.95,0,-1.34,.05,.5,-.34]],
    'stairs': [_FLOOR, [-.95,0,-1.34,.05,.5,-.34], [-.95,.5,-1.34,.05,1,-.84]],
    'wall': [_FLOOR, [.72,0,-.86,.97,1.5,.14]],
    'none': []
}


def topology(mesh, lookup, points):
    """Rendering can skip triangles. Keep the full cloth graph and every pin."""
    mode = mesh.get('physics','full')
    bodies = mesh.get('bodies',[])
    soft = mesh.get('soft',[]) if mode=='full' else []
    if mode=='off' or not (soft or bodies):
        return None
    fabrics = []
    offsets = [0]
    for mat in mesh['materials']:
        offsets.append(offsets[-1]+mat['count'])
    for item in soft:
        i = item['material']
        faces = mesh['indices'][offsets[i]:offsets[i+1]]
        local = {}
        ids = []
        for j in faces:
            if j in local:
                continue
            local[j] = len(ids)
            if j not in lookup:
                v = mesh['vertices'][j]
                lookup[j] = len(points)
                points.append([*v[:3],*v[8:]])
            ids.append(lookup[j])
        fabrics.append(dict(item, ids=ids, faces=[local[j] for j in faces],
                            pins=[local[j] for j in item['pins']],
                            anchors=[[b,local[j],k] for b,j,k in item['anchors']]))
    return dict(engine=mesh.get('engine','bullet'), iterations=mesh.get('solverIterations',14),
                boxes=TERRAINS['flat'] if mesh.get('terrain',True) else [],
                terrains=TERRAINS if mesh.get('terrain',True) else {'none':[]},
                bodies=bodies,joints=mesh.get('joints',[]),soft=fabrics)


class PreviewPool:
    """Private stdio pipes isolate native faults. Evict least recently used sessions."""
    def __init__(self):
        self.lock = threading.RLock()
        self.entries = {}
        self.closed = False

    def register(self, spec):
        if sys.platform!='win32' or platform.machine().lower() not in ('amd64','x86_64'):
            return None
        key = secrets.token_hex(20)
        with self.lock:
            require(not self.closed, '工作台已关闭')
            while len(self.entries)>=4:
                self.release(next(iter(self.entries)))
            self.entries[key] = (spec, None)
        return key

    @staticmethod
    def _stop(proc):
        if proc is None:
            return
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=.4)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        finally:
            proc.stdout.close()

    def release(self, key):
        with self.lock:
            self._stop(self.entries.pop(key,(None,None))[1])

    def close(self):
        with self.lock:
            self.closed = True
            for key in list(self.entries):
                self.release(key)

    def frame(self, q):
        key = q.get('session')
        steps = q.get('steps')
        require(type(steps) is int and 0<=steps<=6, '模拟步数无效')
        with self.lock:
            require(isinstance(key,str) and key in self.entries,'预览已过期，请重新转换')
            spec, proc = self.entries[key]
            terrain = q.get('terrain', 'flat' if spec['boxes'] else 'none')
            require(isinstance(terrain,str) and terrain in spec['terrains'], '预览地形无效')
            del self.entries[key]
            try:
                packet = dict(poses=q['poses'],nodes=q['nodes'],steps=steps,terrain=terrain)
                if proc is None or proc.poll() is not None:
                    self._stop(proc)
                    # Keep at most two native engines alive. Other tabs can resume.
                    active = [(k,v) for k,v in self.entries.items() if v[1] is not None]
                    if len(active)>=2:
                        k,(saved,idle) = active[0]
                        self._stop(idle)
                        self.entries[k] = (saved,None)
                    proc = subprocess.Popen([sys.executable,'-I','-B','-X','utf8',
                                             str(ROOT/'core/live_preview.py')],
                                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL,cwd=ROOT,
                                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    packet['spec'] = spec
                elif q.get('reset') is True:
                    packet['reset'] = True
                proc.stdin.write(json.dumps(packet,allow_nan=False,separators=(',',':')).encode()+b'\n')
                proc.stdin.flush()
                line = proc.stdout.readline(4*1024**2)
                require(line and line.endswith(b'\n'),'物理子进程超时或退出')
                result = json.loads(line)
                require('error' not in result,result.get('error','预览帧无效'))
                self.entries[key] = (spec,proc)
                return result
            except BaseException:
                self._stop(proc)
                raise


def _worker():
    import time
    from core.native_lib import checked_binary
    from core.preview_native import World
    # A hung native call or an abandoned browser tab must not leave a live worker.
    deadline = time.monotonic()+15
    def watchdog():
        while time.monotonic()<deadline:
            time.sleep(.5)
        os._exit(1)
    threading.Thread(target=watchdog,daemon=True).start()
    terrain = None
    world = None
    try:
        _, digest = checked_binary(ROOT)
        library = str(ROOT/'native/factorybullet.dll')
        for line in sys.stdin.buffer:
            deadline = time.monotonic()+10
            q = json.loads(line)
            if world is None or q.get('reset') or terrain!=q['terrain']:
                if world is None:
                    spec = q['spec']
                else:
                    world.close()
                terrain = q['terrain']
                world = World(library, dict(spec, boxes=spec['terrains'][terrain]))
            result = world.frame(q['poses'],q['nodes'],q['steps'])
            result['hash'] = digest
            print(json.dumps(result,allow_nan=False,separators=(',',':')),flush=True)
            deadline = time.monotonic()+90
    except Exception as exc:
        print(json.dumps(dict(error=str(exc)[:160] or '物理初始化失败')),flush=True)
    finally:
        if world is not None:
            world.close()


if __name__=='__main__':
    _worker()
