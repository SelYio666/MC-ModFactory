import ctypes
import math
import os
import sys

F = ctypes.c_float
FP = ctypes.POINTER(ctypes.c_float)


def arr(values):
    values = [float(v) for v in values]
    return (F * len(values))(*values)


def load_lib(path):
    lib = ctypes.CDLL(os.path.abspath(path))
    lib.mf_version.argtypes = []
    lib.mf_version.restype = ctypes.c_int
    lib.mf_create.argtypes = [ctypes.c_int]
    lib.mf_create.restype = ctypes.c_void_p
    lib.mf_destroy.argtypes = [ctypes.c_void_p]
    lib.mf_destroy.restype = None
    lib.mf_body.argtypes = [ctypes.c_void_p, FP]
    lib.mf_body.restype = ctypes.c_int
    lib.mf_joint.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, FP]
    lib.mf_joint.restype = ctypes.c_int
    lib.mf_terrain.argtypes = [ctypes.c_void_p, FP, ctypes.c_int]
    lib.mf_terrain.restype = ctypes.c_int
    lib.mf_step.argtypes = [ctypes.c_void_p, FP, ctypes.c_int, FP, ctypes.c_int]
    lib.mf_step.restype = ctypes.c_int
    return lib


def new_world(lib, iterations=12):
    world = lib.mf_create(iterations)
    assert world, "mf_create returned NULL"
    return world


def add_terrain(lib, world, boxes):
    flat = [v for box in boxes for v in box]
    rc = lib.mf_terrain(world, arr(flat), len(boxes))
    assert rc == 1, f"mf_terrain returned {rc}"


def add_ground(lib, world):
    add_terrain(lib, world, [(-30.0, -2.0, -30.0, 30.0, 0.0, 30.0)])


def add_body(
    lib,
    world,
    shape=0,
    mode=1,
    group=1,
    exclude=0,
    size=(0.5, 0.5, 0.5),
    mass=1.0,
    ld=0.05,
    ad=0.05,
    rest=0.0,
    fric=0.7,
    pos=(0.0, 2.0, 0.0),
    quat=(0.0, 0.0, 0.0, 1.0),
):
    data = [
        shape,
        mode,
        group,
        exclude,
        size[0],
        size[1],
        size[2],
        mass,
        ld,
        ad,
        rest,
        fric,
        pos[0],
        pos[1],
        pos[2],
        quat[0],
        quat[1],
        quat[2],
        quat[3],
    ]
    assert len(data) == 19
    idx = lib.mf_body(world, arr(data))
    assert idx >= 0, f"mf_body returned {idx}"
    return idx


def blank_poses(count):
    return (F * (7 * count))()


def put_pose(poses, idx, pos, quat=(0.0, 0.0, 0.0, 1.0)):
    base = 7 * idx
    for j in range(3):
        poses[base + j] = float(pos[j])
    for j in range(4):
        poses[base + 3 + j] = float(quat[j])


def get_pose(poses, idx):
    base = 7 * idx
    return tuple(float(poses[base + j]) for j in range(7))


def do_step(lib, world, poses, count, impulses=None):
    if impulses:
        impulse_ptr = arr([v for row in impulses for v in row])
        n = len(impulses)
    else:
        impulse_ptr = None
        n = 0
    rc = lib.mf_step(world, poses, count, impulse_ptr, n)
    assert rc >= 0, f"mf_step returned {rc}"
    return rc


def dist3(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def check_pose(p, label):
    assert all(math.isfinite(v) for v in p), f"{label}: non-finite pose {p}"
    q = p[3:7]
    qn = math.sqrt(sum(v * v for v in q))
    assert 0.97 <= qn <= 1.03, f"{label}: bad quaternion norm {qn}"


def joint_data(anchor, jtype, lin=0.4, ang=0.6):
    x, y, z = anchor
    data = [
        x,
        y,
        z,
        0.0,
        0.0,
        0.0,
        1.0,
        float(jtype),
        -lin,
        -lin,
        -lin,
        lin,
        lin,
        lin,
        -ang,
        -ang,
        -ang,
        ang,
        ang,
        ang,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
    ]
    assert len(data) == 26
    return data


def test_version(lib):
    version = lib.mf_version()
    assert version == 326, f"mf_version returned {version}, expected 326"


def test_shapes_landing(lib):
    world = new_world(lib, 16)
    try:
        add_ground(lib, world)
        starts = [(-2.5, 3.0, 0.0), (0.0, 3.0, 0.0), (2.5, 3.0, 0.0)]
        sphere = add_body(lib, world, shape=0, size=(0.5, 0.5, 0.5), pos=starts[0], mass=1.0)
        box = add_body(lib, world, shape=1, size=(0.4, 0.3, 0.5), pos=starts[1], mass=1.0)
        capsule = add_body(lib, world, shape=2, size=(0.3, 0.6, 0.3), pos=starts[2], mass=1.0)
        poses = blank_poses(3)
        for i, pos in enumerate(starts):
            put_pose(poses, i, pos)
        contact = 0
        for _ in range(300):
            contact = do_step(lib, world, poses, 3)
        assert contact > 0, "landing produced no terrain contact"
        sp = get_pose(poses, sphere)
        bp = get_pose(poses, box)
        cp = get_pose(poses, capsule)
        for label, p in (("sphere", sp), ("box", bp), ("capsule", cp)):
            check_pose(p, label)
        assert abs(sp[0] + 2.5) < 0.2 and abs(sp[2]) < 0.2
        assert 0.40 <= sp[1] <= 0.60, f"sphere rest height {sp[1]}"
        assert abs(bp[0]) < 0.2 and abs(bp[2]) < 0.2
        assert 0.22 <= bp[1] <= 0.40, f"box rest height {bp[1]}"
        assert abs(cp[0] - 2.5) < 0.25 and abs(cp[2]) < 0.25
        assert 0.25 <= cp[1] <= 1.0, f"capsule rest height {cp[1]}"
        # The capsule can topple after a vertical landing. Its bottom follows its rotated Y axis.
        for _ in range(300):
            do_step(lib,world,poses,3)
        cp=get_pose(poses,capsule)
        extent=.30+.30*abs(1-2*(cp[3]**2+cp[5]**2))
        assert abs(cp[1]-extent)<.035, f"capsule support height {cp[1]}, expected {extent}"
        before = cp[1]
        for _ in range(60):
            do_step(lib, world, poses, 3)
        check_pose(get_pose(poses, capsule), "capsule settled")
        after = get_pose(poses, capsule)[1]
        assert abs(after - before) < 0.03, f"capsule not settled: {before} -> {after}"
    finally:
        lib.mf_destroy(world)


def test_half_brick_wall(lib):
    world = new_world(lib, 20)
    try:
        add_ground(lib, world)
        starts = []
        bodies = []
        for row in range(4):
            count = 5 if row % 2 == 0 else 4
            start_x = -2.0 if count == 5 else -1.5
            y = 0.25 + row * 0.49
            for col in range(count):
                pos = (start_x + col, y, 0.0)
                starts.append(pos)
                bodies.append(
                    add_body(
                        lib,
                        world,
                        shape=1,
                        mode=1,
                        size=(0.49, 0.24, 0.24),
                        mass=1.0,
                        ld=0.1,
                        ad=0.1,
                        rest=0.0,
                        fric=0.85,
                        pos=pos,
                    )
                )
        n = len(bodies)
        poses = blank_poses(n)
        for i, pos in enumerate(starts):
            put_pose(poses, i, pos)
        contact = 0
        for _ in range(320):
            contact = do_step(lib, world, poses, n)
        assert contact > 0, "wall produced no terrain contact"
        top_heights = []
        for i, body in enumerate(bodies):
            p = get_pose(poses, body)
            check_pose(p, f"brick {i}")
            ix, iy, _ = starts[i]
            assert abs(p[0] - ix) < 0.65, f"brick {i} drifted x: {p[0]} vs {ix}"
            assert abs(p[2]) < 0.55, f"brick {i} drifted z: {p[2]}"
            assert 0.12 < p[1] < iy + 0.28, f"brick {i} bad height {p[1]}"
            if iy > 1.5:
                top_heights.append(p[1])
        assert top_heights, "no top row bricks"
        top_avg = sum(top_heights) / len(top_heights)
        assert 1.42 < top_avg < 1.95, f"wall top row height {top_avg}"
    finally:
        lib.mf_destroy(world)


def test_kinematic_modes(lib):
    world = new_world(lib, 8)
    try:
        add_ground(lib, world)
        kin = add_body(lib, world, shape=0, mode=0, size=(0.3, 0.3, 0.3), pos=(0.0, 2.5, 0.0))
        follow = add_body(lib, world, shape=0, mode=2, size=(0.3, 0.3, 0.3), pos=(5.0, 2.5, 0.0))
        poses = blank_poses(2)
        target_kin = (0.0, 2.5, 0.0)
        target_follow = (5.0, 2.5, 0.0)
        for _ in range(120):
            put_pose(poses, kin, target_kin)
            put_pose(poses, follow, target_follow)
            do_step(lib, world, poses, 2)
        kp = get_pose(poses, kin)
        fp = get_pose(poses, follow)
        check_pose(kp, "kinematic")
        check_pose(fp, "position-follow")
        assert dist3(kp[:3], target_kin) < 0.05, f"kinematic did not hold target: {kp}"
        assert dist3(fp[:3], target_follow) < 0.45, f"follow mode did not hold target: {fp}"
        target_kin2 = (1.5, 1.8, 0.0)
        target_follow2 = (6.5, 1.8, 0.0)
        for _ in range(60):
            put_pose(poses, kin, target_kin2)
            put_pose(poses, follow, target_follow2)
            do_step(lib, world, poses, 2)
        kp2 = get_pose(poses, kin)
        fp2 = get_pose(poses, follow)
        check_pose(kp2, "kinematic moved")
        check_pose(fp2, "position-follow moved")
        assert dist3(kp2[:3], target_kin2) < 0.15, f"kinematic did not move to target: {kp2}"
        assert dist3(fp2[:3], target_follow2) < 0.6, f"follow mode did not move to target: {fp2}"
    finally:
        lib.mf_destroy(world)


def test_masks(lib):
    world = new_world(lib, 16)
    try:
        add_ground(lib, world)
        group = 8
        exclude = 8 | 256
        positions = [(-0.12, 0.8, 0.0), (0.12, 0.8, 0.0), (7.88, 0.8, 0.0), (8.12, 0.8, 0.0)]
        bodies = [
            add_body(lib, world, shape=0, group=group, exclude=exclude, size=(0.5, 0.5, 0.5), pos=positions[0]),
            add_body(lib, world, shape=0, group=group, exclude=exclude, size=(0.5, 0.5, 0.5), pos=positions[1]),
            add_body(lib, world, shape=0, group=group, exclude=0, size=(0.5, 0.5, 0.5), pos=positions[2]),
            add_body(lib, world, shape=0, group=group, exclude=0, size=(0.5, 0.5, 0.5), pos=positions[3]),
        ]
        poses = blank_poses(4)
        for i, pos in enumerate(positions):
            put_pose(poses, i, pos)
        for _ in range(240):
            do_step(lib, world, poses, 4)
        pa, pb, pc, pd = (get_pose(poses, b) for b in bodies)
        for label, p in (("excluded-a", pa), ("excluded-b", pb), ("control-c", pc), ("control-d", pd)):
            check_pose(p, label)
            assert 0.36 <= p[1] <= 0.65, f"{label} did not land on terrain: y={p[1]}"
        sep_excluded = math.hypot(pa[0] - pb[0], pa[2] - pb[2])
        sep_control = math.hypot(pc[0] - pd[0], pc[2] - pd[2])
        assert sep_excluded < 0.4, f"excludeMask pair still collided, separation={sep_excluded}"
        assert sep_control > 0.8, f"non-excluded pair did not separate, separation={sep_control}"
    finally:
        lib.mf_destroy(world)


def probe_joint_type(lib, jtype):
    world = lib.mf_create(4)
    if not world:
        return False
    try:
        body = add_body(lib, world, shape=0, size=(0.25, 0.25, 0.25), pos=(0.0, 2.0, 0.0))
        return lib.mf_joint(world, -1, body, arr(joint_data((0.0, 2.0, 0.0), jtype))) > 0
    finally:
        lib.mf_destroy(world)


def valid_joint_types(lib):
    return [jtype for jtype in range(9) if probe_joint_type(lib, jtype)]


def test_joints(lib):
    found = valid_joint_types(lib)
    assert found == list(range(6)), f"expected at least six joint types, accepted: {found}"
    types = found[:6]
    world = new_world(lib, 16)
    try:
        add_ground(lib, world)
        poses = blank_poses(6)
        attached = []
        for i, jtype in enumerate(types):
            anchor = (-12.5 + 5.0 * i, 2.5, 0.0)
            body = add_body(lib, world, shape=0, size=(0.25, 0.25, 0.25), mass=1.0, pos=anchor)
            rc = lib.mf_joint(world, -1, body, arr(joint_data(anchor, jtype, 0.35, 0.6)))
            assert rc > 0, f"joint type {jtype} was rejected ({rc})"
            put_pose(poses, body, anchor)
            attached.append((body, anchor, jtype))
        for _ in range(150):
            do_step(lib, world, poses, 6)
        for body, anchor, jtype in attached:
            p = get_pose(poses, body)
            check_pose(p, f"joint type {jtype}")
            d = dist3(p[:3], anchor)
            assert d < 0.7, f"joint type {jtype} escaped anchor by {d}"
    finally:
        lib.mf_destroy(world)


def test_impulses(lib):
    world = new_world(lib, 12)
    try:
        add_ground(lib, world)
        starts = [(-6.0, 4.0, 0.0), (-2.0, 4.0, 0.0), (2.0, 4.0, 0.0), (6.0, 4.0, 0.0)]
        bodies = [
            add_body(lib, world, shape=0, size=(0.3, 0.3, 0.3), mass=1.0, pos=pos)
            for pos in starts
        ]
        poses = blank_poses(4)
        for i, pos in enumerate(starts):
            put_pose(poses, i, pos)
        impulses = [
            [bodies[1], 0, 0.0, 4.0, 0.0, 0.0, 0.0, 0.0],
            [bodies[2], 1, 0.0, 4.0, 0.0, 0.0, 0.0, 0.0],
            [bodies[3], 0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0],
        ]
        do_step(lib, world, poses, 4, impulses)
        control = get_pose(poses, bodies[0])
        world_hit = get_pose(poses, bodies[1])
        local_hit = get_pose(poses, bodies[2])
        for label, p in (("control", control), ("world impulse", world_hit), ("local impulse", local_hit)):
            check_pose(p, label)
        assert world_hit[1] > control[1] + 0.04, f"world impulse not applied: {world_hit[1]} vs {control[1]}"
        assert local_hit[1] > control[1] + 0.04, f"local impulse not applied: {local_hit[1]} vs {control[1]}"
        assert abs(world_hit[1] - local_hit[1]) < 0.02, "world/local identity impulses diverged"
        for _ in range(10):
            do_step(lib, world, poses, 4)
        torqued = get_pose(poses, bodies[3])
        check_pose(torqued, "torque impulse")
        q = torqued[3:7]
        assert abs(q[0]) + abs(q[1]) + abs(q[2]) > 0.01, f"torque impulse did not rotate body: {q}"
    finally:
        lib.mf_destroy(world)


def test_release(lib):
    types = valid_joint_types(lib)
    for k in range(20):
        world = lib.mf_create(4 + (k % 3) * 4)
        assert world, f"mf_create failed on cycle {k}"
        try:
            if k % 3 != 0:
                add_ground(lib, world)
            if k % 4 != 0:
                pos = (0.0, 2.0, 0.0)
                body = add_body(lib, world, shape=0, size=(0.3, 0.3, 0.3), pos=pos)
                poses = blank_poses(1)
                put_pose(poses, 0, pos)
                if k % 2 == 1 and types:
                    assert lib.mf_joint(world, -1, body, arr(joint_data(pos, types[0], 0.35, 0.6))) > 0
                for _ in range(3):
                    do_step(lib, world, poses, 1)
        finally:
            lib.mf_destroy(world)
    assert lib.mf_version() == 326
    world = new_world(lib, 8)
    try:
        add_ground(lib, world)
        pos = (0.0, 2.0, 0.0)
        add_body(lib, world, shape=0, size=(0.3, 0.3, 0.3), pos=pos)
        poses = blank_poses(1)
        put_pose(poses, 0, pos)
        do_step(lib, world, poses, 1)
    finally:
        lib.mf_destroy(world)


def main():
    if len(sys.argv) < 2:
        print("usage: python check_native.py <path-to-dll>")
        return 2
    try:
        lib = load_lib(sys.argv[1])
    except Exception as exc:
        print(f"FAIL load: {exc}")
        return 1
    tests = [
        ("version", test_version),
        ("shapes_landing", test_shapes_landing),
        ("half_brick_wall", test_half_brick_wall),
        ("kinematic_modes", test_kinematic_modes),
        ("masks", test_masks),
        ("joints", test_joints),
        ("impulses", test_impulses),
        ("release", test_release),
    ]
    for name, fn in tests:
        try:
            fn(lib)
        except Exception as exc:
            print(f"FAIL {name}: {exc}")
            return 1
        print(f"ok {name}")
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
