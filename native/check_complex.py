"""Off-centre cloth contacts. Only pass trusted local Bullet builds."""
import argparse
from pathlib import Path

from check_fast import fabric, load, sample
from check_native import add_body, add_terrain, arr, blank_poses, do_step, new_world, put_pose


def moving_driver(dll, shape, y, z, direction, distance, mask=0):
    """Cross an open face, clear of its vertices, edge midpoints and centroid."""
    world = new_world(dll)
    try:
        add_body(dll, world, mode=0, shape=shape, size=(.012, .03, .012),
                 pos=(-direction*.53, y, z))
        poses = blank_poses(1)
        put_pose(poses, 0, (direction*distance, y, z))
        fabric(dll, world, [(0, 0, 0), (0, .8, 0), (0, 0, .8)], [0, 1, 2], mask)
        do_step(dll, world, poses, 1)
        return [direction*x for x in sample(dll, world, 3)[::3]]
    finally:
        dll.mf_destroy(world)


def moving_patch(dll, shape, kind):
    """Sweep cloth or rope past a small fixed primitive or a thin terrain box."""
    world = new_world(dll)
    try:
        rope = kind == 'rope'
        z = 0 if rope else .13
        if shape == 3:
            add_terrain(dll, world, [(-.014, .295, z-.014, .014, .325, z+.014)])
        else:
            add_body(dll, world, mode=0, shape=shape, size=(.014, .03, .014),
                     pos=(0, .31, z))
        vertices = [(-.36, 0, 0), (-.36, .8, 0)]
        if not rope:
            vertices.append((-.36, 0, .8))
        pins = [0] if kind == 'pin' else []
        anchors = [0, 0, int(kind == 'excluded')] if kind in ('anchor', 'excluded') else []
        fields = [len(vertices), 3, len(pins), len(anchors)//3, int(rope), 0, 0, 1,
                  2, 4, .2, .006, 0, 1, .06, 0, 0, 0, 0, .3, 1, 1, 1, 1, .95,
                  1, 1, 1, .5, .5, .5, 0, 6, 0, 1, .95, .44, 0,
                  *[v for xyz in vertices for v in xyz], 0, 1, len(vertices)-1,
                  *pins, *anchors]
        assert dll.mf_fabric(world, arr(fields), len(fields)) == 0
        target = arr(t for x, y, z in vertices for t in (-x, y, z))
        assert dll.mf_pin(world, 0, target, len(vertices)) == 1
        return sample(dll, world, len(vertices))[::3]
    finally:
        dll.mf_destroy(world)


def folded_grid(dll, flags):
    """Measure every narrow post at its centre after each forced pose update."""
    world = new_world(dll)
    try:
        h, w = 15, 18
        vertices = [(-.32+.02*(i%2), j*.12, i*.12) for j in range(h) for i in range(w)]
        posts = [(j, i) for j in range(h-1) for i in range(w-1)]
        faces = []
        for j, i in posts:
            k = j*w+i
            faces.extend([k, k+w, k+1, k+1, k+w, k+w+1])
        boxes = [(-.008, .12*j+.023, .12*i+.009, .008, .12*j+.035, .12*i+.021)
                 for j, i in posts]
        add_terrain(dll, world, boxes)
        fabric(dll, world, vertices, faces, follow=1., flags=flags)
        target = arr(t for _, y, z in vertices for t in (.33, y, z))
        misses = []
        for _ in range(8):
            assert dll.mf_pin(world, 0, target, len(vertices)) == 1
            points = sample(dll, world, len(vertices))
            # Contacts may also move vertices sideways. Interpolate at each
            # post's world-space centre using the actual projected triangle.
            missed = 0
            for j, i in posts:
                k = j*w+i
                a, b, c = [points[3*n:3*n+3] for n in (k, k+w, k+1)]
                by, bz = b[1]-a[1], b[2]-a[2]
                cy, cz = c[1]-a[1], c[2]-a[2]
                y, z = .12*j+.029-a[1], .12*i+.015-a[2]
                det = by*cz-bz*cy
                if abs(det) < 1e-10:
                    missed += 1
                    continue
                u, v = (y*cz-z*cy)/det, (by*z-bz*y)/det
                if min(u, v, 1-u-v)<0 or a[0]*(1-u-v)+b[0]*u+c[0]*v > -.008:
                    missed += 1
            misses.append(missed)
            do_step(dll, world, None, 0)
        return len(posts), misses
    finally:
        dll.mf_destroy(world)


def run(path, baseline=False):
    dll = load(path)
    failures = []

    def report(name, ok, details):
        state = 'BASELINE' if baseline else ('PASS' if ok else 'FAIL')
        print(state, name, details, flush=True)
        if not ok:
            failures.append(name)

    positions = ((.18, .12), (.41, .17), (.51, .19), (.63, .11), (.32, .42))
    for shape in range(3):
        misses = []
        for y, z in positions:
            for direction in (-1, 1):
                for distance in (.039, .67, 1.4):
                    x = moving_driver(dll, shape, y, z, direction, distance)
                    # 0.012 collider radius plus 0.006 cloth margin.
                    if max(abs(t-distance-.018) for t in x) > .002:
                        misses.append((y, z, direction, distance))
        report(f'driver shape={shape}', not misses, f'misses={len(misses)}/30')
        for name, y, z, mask in [('outside', .7, .7, 0), ('masked', .18, .12, 2)]:
            drift = max(map(abs, moving_driver(dll, shape, y, z, 1, .67, mask)))
            report(f'{name} shape={shape}', drift < .0001, f'drift={drift:.6f}')

    for shape in range(4):
        kinds = ['face', 'rope', 'pin']
        if shape != 3:
            kinds.extend(['anchor', 'excluded'])
        for kind in kinds:
            x = moving_patch(dll, shape, kind)
            if kind == 'excluded':
                ok = all(abs(t-.36) < .0001 for t in x)
            elif kind in ('pin', 'anchor'):
                # The obstacle centre is on the material point with these weights.
                contact = x[0]*(1-.44/.8) + x[1]*.31/.8 + x[2]*.13/.8
                ok = abs(x[0]-.36) < .0001 and abs(contact+.02) < .001
            else:
                ok = all(abs(t+.02) < .001 for t in x)
            report(f'{kind} shape={shape}', ok, f'x={[round(t, 5) for t in x]}')

    for flags in (1, 7):
        count, missed = folded_grid(dll, flags)
        report(f'folded grid flags={flags}', missed[0] == 0, f'misses={missed[0]}/{count}')
        # Repeatedly teleporting the whole panel through 238 obstacles creates
        # competing constraints. Record residual misses, including on success.
        report(f'forced poses flags={flags}', max(missed)*8 <= count,
               f'misses per pose={missed} of {count}')
    if not baseline:
        if failures:
            raise SystemExit('Failed checks: ' + ', '.join(failures))
        print('COMPLEX_CONTACTS_PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dll', nargs='?', type=Path, default=Path(__file__).with_name('factorybullet.dll'))
    parser.add_argument('--baseline', type=Path, help='trusted previous build for comparison only')
    args = parser.parse_args()
    if args.baseline:
        run(args.baseline, baseline=True)
    run(args.dll)
