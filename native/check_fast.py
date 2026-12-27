"""Exercise high-speed contacts in a trusted factorybullet.dll build."""
import ctypes as c
import math
import sys
from pathlib import Path
from check_native import (add_body, add_terrain, arr, blank_poses, do_step, get_pose,
                          load_lib, new_world, put_pose)


def load(path):
    dll = load_lib(path)
    pointer = c.POINTER(c.c_float)
    dll.mf_fabric.argtypes = [c.c_void_p, pointer, c.c_int]
    for name in ('mf_pin', 'mf_read'):
        getattr(dll, name).argtypes = [c.c_void_p, c.c_int, pointer, c.c_int]
    return dll


def horizontal_strike(dll, shape, speed):
    """Fire a long object at a 1/128-block wall. Its true extent exceeds the CCD sphere."""
    world = new_world(dll)
    try:
        add_terrain(dll, world, [(0, -2, -2, 1/128, 2, 2)])
        size = ((.03, .03, .03), (.2, .02, .02), (.02, .36, .02))[shape]
        start = (-.6, .2, 0)
        rotation = (0, 0, math.sqrt(.5), math.sqrt(.5)) if shape == 2 else (0,0,0,1)
        add_body(dll, world, shape=shape, size=size, pos=start, quat=rotation)
        poses = blank_poses(1)
        put_pose(poses, 0, start, rotation)
        deepest = -1.
        for frame in range(5):
            do_step(dll, world, poses, 1, None if frame else [[0,0,speed,0,0,0,0,0]])
            x, _, _, a,b,c,d = get_pose(poses, 0)
            xx, xy, xz = 1-2*(b*b+c*c), 2*(a*b-c*d), 2*(a*c+b*d)
            radius = (size[0], sum(abs(t)*s for t,s in zip((xx,xy,xz),size)),
                      size[0] + abs(xy)*size[1]/2)[shape]
            deepest = max(deepest, x+radius)
        return deepest
    finally:
        dll.mf_destroy(world)


def moving_strike(dll, mode, exclude=False):
    """A kinematic PMX box crosses a small dynamic sphere between simulation frames."""
    world = new_world(dll)
    try:
        add_body(dll, world, size=(.03,.03,.03), pos=(0,.2,0))
        add_body(dll, world, mode=mode, shape=1, size=(.009,.4,.4), pos=(-.53,.2,0),
                 group=2, exclude=2 if exclude else 0)
        poses = blank_poses(2)
        put_pose(poses, 0, (0,.2,0))
        put_pose(poses, 1, (.67,.2,0))
        do_step(dll, world, poses, 2)
        return get_pose(poses, 0)[0]
    finally:
        dll.mf_destroy(world)


def fabric(dll, world, vertices, faces, mask=0, pins=(), follow=0., flags=1):
    fields = [len(vertices), len(faces), len(pins), 0, 0,0,mask,flags,2,4,.2,.006,0,
              1,.06,0,0,0,0,.3,follow,1,1,1,.95, 1,1,1,.5,.5,.5, 0,6,0,1,.95,.44,0,
              *[p for v in vertices for p in v], *faces, *pins]
    assert dll.mf_fabric(world, arr(fields), len(fields)) == 0


def sample(dll, world, count):
    result = arr([0.]*(3*count))
    assert dll.mf_read(world, 0, result, count) >= 0
    assert all(math.isfinite(v) and abs(v)<10 for v in result)
    return result


def moving_cloth(dll, shape, mask=0, coarse=False):
    """Drive a sphere/box/capsule through free cloth. In coarse mode only a face interior is hit."""
    world = new_world(dll)
    try:
        add_body(dll, world, mode=0, shape=shape, size=(.04,.1,.04), pos=(-.53,0,0))
        poses = blank_poses(1)
        put_pose(poses, 0, (.67,0,0))
        r = .25 if coarse else .012
        vertices = [(0,r,0), (0,-r*.5,r*.86), (0,-r*.5,-r*.86)]
        fabric(dll, world, vertices, [0,1,2], mask)
        do_step(dll, world, poses, 1)
        points = sample(dll, world, len(vertices))
        return sum(points[::3])/len(vertices) if coarse else min(points[::3])
    finally:
        dll.mf_destroy(world)


def folded_panel(dll, flags):
    """A folded 21x18 panel repeatedly tracks animation across a thin wall."""
    world = new_world(dll)
    try:
        add_terrain(dll, world, [(0,-2,-2,1/128,2,2)])
        n, m = 21, 18
        vertices = []
        faces = []
        for j in range(m):
            for i in range(n):
                vertices.append((-.28+(i%2)*.022, .6-j*.04, (i-n//2)*.03))
                k = j*n+i
                if i*j:
                    faces.extend([k-n-1,k-n,k,k-n-1,k,k-1])
        fabric(dll, world, vertices, faces, pins=list(range(n)), follow=.9, flags=flags)
        deepest = -1
        for frame in range(20):
            target = [.38 if frame%2 else -.28, .62, 0]
            xyz = [(x if i<n else target[0], y, z) for i,(x,y,z) in enumerate(vertices)]
            assert dll.mf_pin(world, 0, arr(t for v in xyz for t in v), len(xyz)) == 1
            do_step(dll, world, None, 0)
            points = sample(dll, world, len(vertices))
            deepest = max(deepest, max(points[n*3::3]))
            assert all(abs(points[3*i]-xyz[i][0])<1e-5 for i in range(n))
        return deepest
    finally:
        dll.mf_destroy(world)


def changing_support(dll):
    """Stand on grass, add bottom slabs, replace with stairs and remove them."""
    world = new_world(dll)
    try:
        # Five pinned vertices, ten rows, some slack at the bottom.
        vertices = [((i-2)*.05, 1.05-j*.123, .24+j*.003) for j in range(10) for i in range(5)]
        faces = []
        for j in range(1,10):
            for i in range(1,5):
                k=j*5+i
                faces.extend([k-6,k-5,k,k-6,k,k-1])
        dirt = (-3,-2,-3,4,0,4)
        slab = (-1,0,-1,2,.5,2)
        tread = (-1,.5,0,2,1,.5)
        stages = [([dirt],0), ([slab,dirt],.5), ([dirt,tread,slab],1), ([dirt],0)]
        result = []
        last = 0.
        for stage,(boxes,top) in enumerate(stages):
            add_terrain(dll, world, boxes)
            if stage == 0:
                fabric(dll, world, vertices, faces, pins=list(range(5)))
            worst = -10.
            nearest = 10.
            for frame in range(120):
                # The terrain update can precede completion of remote interpolation.
                lift = last+(top-last)*min(1.,frame/8.)
                xyz = arr(t for x,y,z in vertices for t in (x,y+lift,z))
                assert dll.mf_pin(world,0,xyz,len(vertices)) == 1
                do_step(dll, world, None, 0)
                points = sample(dll,world,len(vertices))
                if frame >= 42:
                    gaps = []
                    for x,y,z in zip(points[::3],points[1::3],points[2::3]):
                        support = max(box[4] for box in boxes if box[0]<=x<=box[3] and box[2]<=z<=box[5])
                        gaps.append(y-support)
                    worst = max(worst,-min(gaps))
                    nearest = min(nearest,min(abs(g) for g in gaps))
            result.append((worst,nearest))
            last = top
        return result
    finally:
        dll.mf_destroy(world)


def main():
    dll = load(sys.argv[1] if len(sys.argv)>1 else Path(__file__).with_name('factorybullet.dll'))
    failures = []
    def check(name, value, accept):
        print('PASS' if accept else 'FAIL', name, round(value, 6), flush=True)
        if not accept:
            failures.append(name)
    for shape in range(3):
        for speed in (36, 72, 180):
            x = horizontal_strike(dll, shape, speed)
            check(f'wall penetration shape={shape} speed={speed}', x, -.05 <= x < .003)
        x = moving_cloth(dll, shape)
        check(f'cloth pushed by shape={shape}', x, .69 < x < 1.3)
    for mode in (0,2):
        x = moving_strike(dll, mode)
        check(f'dynamic pushed by mode={mode}', x, .70 < x < 1.1)
        x = moving_strike(dll, mode, True)
        check(f'masked rigid mode={mode}', x, abs(x)<.001)
    x = moving_cloth(dll, 0, mask=2)
    check('masked cloth', x, abs(x)<.001)
    x = moving_cloth(dll, 0, coarse=True)
    check('coarse face contact', x, .69 < x < 1.3)
    for flags in (1,7):
        x = folded_panel(dll, flags)
        check(f'folded panel penetration flags={flags}', x, -.08 < x <= .0001)
    for name,(depth,gap) in zip(('grass','slab','stairs','cleared'),changing_support(dll)):
        check(f'updated terrain {name} penetration', depth, depth<=.0001 and gap<.055)
    if failures:
        raise SystemExit(f'{len(failures)} failed checks')
    print('FAST_CONTACTS_PASS')


if __name__ == '__main__':
    main()
