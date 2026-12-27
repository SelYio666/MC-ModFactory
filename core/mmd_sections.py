"""Bounded PMX morph/dynamics and VMD expression/IK import for the mesh renderer."""
import math
import struct

from toolchain.tools.pmx_reader import _Reader
from .schema import require
from .vmd_motion import _normalize_name


def _count(r, limit, label):
    n = r.u32()
    require(n <= limit, f'{label} 数量超过 {limit}')
    return n


def _floats(r, n):
    row = list(struct.unpack(f'<{n}f', r.bytes(4*n)))
    require(all(math.isfinite(x) and abs(x) <= 1e7 for x in row), 'PMX 参数非有限或超出范围')
    return row


def _index(r, width, limit, label, *, wildcard=False):
    index = r.index(width)
    require(0 <= index < limit or (wildcard and index == -1), f'PMX {label}索引越界')
    return index


def _vertex(r, width, vertices):
    # Unlike all other PMX index types, vertex indices are unsigned.
    n = int.from_bytes(r.bytes(width), 'little')
    require(n < vertices, 'PMX 形态或柔体顶点越界')
    return n


def _name(r, encoding):
    b = r.text()
    require(len(b) <= 4096, 'PMX 形态名过长')
    s = b.decode(encoding).rstrip('\0')
    require('\0' not in s, 'PMX 形态名包含空字符')
    return s


def _delta(r, scale, origin=(0., 0., 0.)):
    x, y, z = _floats(r, 3)
    v = [(x-origin[0])*scale, (y-origin[1])*scale, (origin[2]-z)*scale]
    require(max(map(abs, v)) <= 1e7, 'PMX 位置或位移超过游戏范围')
    return v


def _angle(r):
    x, y, z = _floats(r, 3)
    return [-x, -y, z]


def _morphs(r, h, scale, vertices, bones, materials):
    encoding = 'utf-8' if h[0] else 'utf-16-le'
    n = _count(r, 2048, 'PMX 形态')
    morphs, budget = [], 6_000_000
    for _ in range(n):
        names = [_name(r, encoding), _name(r, encoding)]
        panel, kind = r.u8(), r.u8()
        require(panel <= 4 and kind <= 10, '未知 PMX 形态类别')
        size = _count(r, 500_000, 'PMX 形态偏移')
        budget -= size * (2, 4, 8, 5, 5, 5, 5, 5, 30, 2, 8)[kind]
        require(budget >= 0, 'PMX 形态数据过大')
        rows = []
        for _ in range(size):
            if kind in (0, 9):
                row = [_index(r, h[6], n, '组合形态'), *_floats(r, 1)]
            elif kind == 1:
                row = [_vertex(r, h[2], vertices), *_delta(r, scale)]
            elif kind == 2:
                bone = _index(r, h[5], bones, '骨骼形态')
                d = _delta(r, scale)
                x, y, z, w = _floats(r, 4)
                length = math.hypot(x, y, z, w)
                require(length > 1e-8, 'PMX 骨骼形态四元数无效')
                row = [bone, *d, -x/length, -y/length, z/length, w/length]
            elif 3 <= kind <= 7:
                row = [_vertex(r, h[2], vertices), *_floats(r, 4)]
            elif kind == 8:
                material = _index(r, h[4], materials, '材质形态', wildcard=True)
                op = r.u8()
                require(op in (0, 1), 'PMX 材质形态运算无效')
                row = [material, op, *_floats(r, 28)]
            else:
                body, local = r.index(h[7]), r.u8()
                require(local in (0, 1), 'PMX 冲量形态坐标系无效')
                row = [body, local, *_delta(r, scale), *_angle(r)]  # checked after bodies
            rows.append(row)
        morphs.append(dict(names=names, type=kind, rows=rows))

    # Validate group / flip dependencies iteratively; forward references are legal.
    degree = [0]*n
    for morph in morphs:
        if morph['type'] in (0, 9):
            for target, _ in morph['rows']:
                degree[target] += 1
    ready = [i for i, value in enumerate(degree) if not value]
    for i in ready:
        if morphs[i]['type'] in (0, 9):
            for target, _ in morphs[i]['rows']:
                degree[target] -= 1
                if not degree[target]:
                    ready.append(target)
    require(len(ready)==n, 'PMX 形态存在循环引用')
    return morphs


def _skip_display(r, h, bones, morphs):
    remaining = 500_000
    for _ in range(_count(r, 8192, 'PMX 显示分组')):
        r.text()
        r.text()
        require(r.u8() <= 1, 'PMX 显示分组标志无效')
        count = _count(r, remaining, 'PMX 显示项')
        remaining -= count
        for _ in range(count):
            kind = r.u8()
            require(kind <= 1, 'PMX 显示项类型无效')
            _index(r, h[5+kind], morphs if kind else bones, '显示项')


def _body(r, h, scale, origin, bones):
    r.text()
    r.text()
    bone = _index(r, h[5], bones, '刚体骨骼', wildcard=True)
    group, mask, shape = r.u8(), r.u16(), r.u8()
    require(group < 16 and shape <= 2, 'PMX 刚体组或形状无效')
    size = [s * scale for s in _floats(r, 3)]
    require(min(size) >= 0 and max(size) <= 4096, 'PMX 刚体尺寸无效')
    pos = _delta(r, scale, origin)
    rot = _angle(r)
    mass, linear, angular, bounce, friction = _floats(r, 5)
    mode = r.u8()
    require(mode < 3 and min(mass, linear, angular, bounce, friction) >= 0, '刚体物理参数无效')
    return dict(bone=bone, group=group, mask=mask, shape=shape, size=size, pos=pos, rot=rot,
                mass=mass, linear=linear, angular=angular, bounce=bounce, friction=friction, mode=mode)


def _joint(r, h, scale, origin, bodies):
    r.text()
    r.text()
    kind = r.u8()
    require(kind <= 5, '未知 PMX 关节类型')
    a = _index(r, h[7], bodies, '关节刚体', wildcard=True)
    b = _index(r, h[7], bodies, '关节刚体', wildcard=True)
    require(a != -1 or b != -1, '关节两端不能同时为空')
    pos = _delta(r, scale, origin)
    rot = _angle(r)
    # PMX 2.1 joints repurpose several limit fields as dimensionless motor settings.
    start = r.offset
    low, high = _delta(r, scale), _delta(r, scale)
    rlow, rhigh = _angle(r), _angle(r)
    # Reflecting a constrained axis negates AND exchanges its limits. Preserve
    # intentionally inverted limits (the Bullet representation of a free axis).
    low[2], high[2] = high[2], low[2]
    rlow[:2], rhigh[:2] = rhigh[:2], rlow[:2]
    spring, twist = _floats(r, 3), _floats(r, 3)
    if kind==3:
        # Cone: damping, threshold, enable and impulse share the translation slots.
        # The three angle spans are unsigned. Only the motor target needs reflection.
        low, high, rlow, rhigh = [list(struct.unpack_from('<3f',r.data,start+i*12)) for i in range(4)]
        twist[:2] = [-x for x in twist[:2]]
    elif kind==4:
        # Slider uses frame X. Angular X changes handedness, linear X changes units.
        spring[1] *= scale
        twist[1] *= -1
        require(abs(spring[1])<=1e7,'滑块目标速度越界')
    elif kind==5:
        # Hinge uses the frame Z axis but stores limits in the X slots.
        rlow[0],rhigh[0] = -rhigh[0],-rlow[0]
    return dict(type=kind, a=a, b=b, pos=pos, rot=rot, min=low, max=high,
                rmin=rlow, rmax=rhigh, spring=spring, twist=twist)


def _soft(r, h, scale, vertices, materials, bodies):
    r.text()
    r.text()
    shape = r.u8()
    material = _index(r, h[4], materials, '柔体材质')
    group, mask, flags = r.u8(), r.u16(), r.u8()
    require(shape <= 1 and group < 16 and flags <= 7, 'PMX 柔体组、标志或形状无效')
    distance, clusters = r.i32(), r.i32()
    mass, margin = _floats(r, 2)
    margin *= scale
    aero = r.i32()
    require(min(mass, margin, distance, clusters) >= 0 and margin <= 4096 and 0 <= aero <= 4,
            'PMX 柔体参数无效')
    config, cluster = _floats(r, 12), _floats(r, 6)
    iterations = [r.i32() for _ in range(4)]
    require(min(iterations) >= 0, 'PMX 柔体迭代次数无效')
    stiffness = _floats(r, 3)
    anchors = []
    for _ in range(_count(r, 12000, 'PMX 柔体锚点')):
        body = _index(r, h[7], bodies, '柔体锚点刚体')
        vertex = _vertex(r, h[2], vertices)
        near = r.u8()
        require(near <= 1, 'PMX 柔体锚点标志无效')
        anchors.append([body, vertex, near])
    pins = [_vertex(r, h[2], vertices) for _ in range(_count(r, min(vertices, 12000), 'PMX 柔体钉点'))]
    return dict(shape=shape, material=material, group=group, mask=mask, flags=flags,
                distance=distance, clusters=clusters, mass=mass, margin=margin, aero=aero,
                config=config, cluster=cluster, iterations=iterations, stiffness=stiffness,
                anchors=anchors, pins=pins)


def sections(r: _Reader, header: bytes, version: float, scale: float, origin: list[float],
             vertices: int, bones: int, materials: int) -> dict:
    """Consume the PMX stream immediately following its bone table."""
    morphs = _morphs(r, header, scale, vertices, bones, materials)
    _skip_display(r, header, bones, len(morphs))
    bodies = [_body(r, header, scale, origin, bones) for _ in range(_count(r, 512, 'PMX 刚体'))]
    for morph in morphs:
        if morph['type'] == 10:
            require(all(0 <= row[0] < len(bodies) for row in morph['rows']), 'PMX 冲量刚体索引越界')
    joints = [_joint(r, header, scale, origin, len(bodies)) for _ in range(_count(r, 1024, 'PMX 关节'))]
    soft = []
    if version >= 2.1:
        soft = [_soft(r, header, scale, vertices, materials, len(bodies))
                for _ in range(_count(r, 64, 'PMX 柔体'))]
    require(r.offset == len(r.data), 'PMX 尾部数据与声明版本不一致')
    return dict(morphs=morphs, bodies=bodies, joints=joints, soft=soft, warnings=[])


def _name_map(pairs, width):
    lookup, prefixes = {}, {}
    for i, pair in enumerate(pairs):
        for name in pair:
            key = _normalize_name(name)
            if key:
                lookup.setdefault(key, i)
            # VMD keys use fixed CP932 byte fields. Map a truncated name only
            # if that prefix has one owner and is not another bone's full name.
            try:
                raw = name.encode('cp932')
            except UnicodeEncodeError:
                continue
            if len(raw) > width:
                short = _normalize_name(raw[:width].decode('cp932', 'ignore'))
                if short and prefixes.setdefault(short, i) != i:
                    prefixes[short] = None
    for key, i in prefixes.items():
        if i is not None:
            lookup.setdefault(key, i)
    return lookup


def _tracks(table):
    return {str(i): [[frame / 30., keys[frame]] for frame in sorted(keys)]
            for i, keys in sorted(table.items())}


def motion_extras(data: bytes, morphs: list, names: list[list[str]], aliases=None) -> tuple[dict, list[str]]:
    """Read the morph and IK tables of a VMD 0002, including expression-only takes."""
    r = _Reader(data, 'VMD')
    require(r.bytes(30).split(b'\0', 1)[0] == b'Vocaloid Motion Data 0002', 'VMD 文件头无效')
    r.bytes(20)
    r.bytes(_count(r, 60000, 'VMD 骨骼帧') * 111)

    def count(limit, label):
        # Old exporters may leave out entire trailing blocks.
        return _count(r, limit, label) if r.offset < len(data) else 0

    def lookup(width, mapping):
        raw_name = r.bytes(width).split(b'\0', 1)[0]
        key = _normalize_name(raw_name.decode('cp932'))
        if key in mapping:
            return mapping[key]
        # Some Chinese exports mix CP936 and CP932 in the same file. Only
        # accept the alternate spelling if the model actually contains it.
        try:
            alternative = _normalize_name(raw_name.decode('gbk'))
        except UnicodeDecodeError:
            return None
        return mapping.get(alternative)

    def put(table, key, frame, value):
        if key is not None:
            table.setdefault(key, {})[frame] = value
            return 0
        return 1

    expressions, switches, warnings = {}, {}, []
    size = count(60000, 'VMD 表情帧')
    mapping = _name_map((m['names'] for m in morphs), 15) if size else {}
    missing = 0
    for _ in range(size):
        index = lookup(15, mapping)
        frame, weight = r.u32(), r.f32()
        require(frame <= 18000 and math.isfinite(weight) and abs(weight) <= 1e7, 'VMD 表情帧时间或权重无效')
        missing += put(expressions, index, frame, weight)
    if missing:
        warnings.append(f'{missing} 条表情关键帧未匹配到 PMX 形态。')
    for width in (61, 28, 9):  # camera, light, self-shadow
        n = count(1_000_000, 'VMD 非角色帧')
        require(n * width <= len(data)-r.offset, 'VMD 非角色轨道截断')
        r.offset += n * width
    size = count(60000, 'VMD IK 帧')
    mapping = _name_map(names, 20) if size else {}
    if size and aliases:
        targets = mapping.copy()
        for source, target in aliases.items():
            mapping[_normalize_name(source)] = targets.get(_normalize_name(target))
    missing, budget = 0, 60000
    for _ in range(size):
        frame, visible = r.u32(), r.u8()
        require(frame <= 18000 and visible in (0, 1), 'VMD IK 帧时间或显示标志无效')
        n = _count(r, budget, 'VMD IK 开关')
        budget -= n
        for _ in range(n):
            index, enabled = lookup(20, mapping), r.u8()
            require(enabled in (0, 1), 'VMD IK 开关值无效')
            missing += put(switches, index, frame, enabled)
    if missing:
        warnings.append(f'{missing} 条 IK 开关未匹配到 PMX 骨骼。')
    return dict(expressions=_tracks(expressions), ikSwitch=_tracks(switches)), warnings
