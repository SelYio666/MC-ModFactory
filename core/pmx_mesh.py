"""Convert PMX 2.x geometry to the player renderer's indexed, skinned mesh.

All file lookups are left to the asset importer. PMX texture names are opaque here.
"""
import math
import struct

from toolchain.tools.pmx_reader import _Reader, parse_pmx
from .schema import require


def _floats(r, count):
    values = struct.unpack(f'<{count}f', r.bytes(4 * count))
    require(all(map(math.isfinite, values)), 'PMX 中存在非有限浮点数')
    return values


def _name(r, encoding):
    value = r.text()
    require(len(value) <= 4096, 'PMX 骨骼名或贴图路径过长')
    name = value.decode(encoding).rstrip('\0')
    require('\0' not in name, 'PMX 名称中含有空字符')
    return name


def _weights(r, width, seen):
    kind = r.u8()
    require(kind in (0, 1, 2, 3, 4), 'PMX 顶点变形类型无效')
    seen.add(kind)
    ids = [r.index(width) for _ in range((1, 2, 4, 2, 4)[kind])]
    if kind == 0:
        weights = (1.0,)
    elif kind in (1, 3):
        w = r.f32()
        weights = (w, 1 - w)
        if kind == 3:
            _floats(r, 9)  # SDEF center, R0 and R1
    else:
        weights = _floats(r, 4)
    total = sum(weights)
    require(total > 0 and all(0 <= w <= 1 for w in weights), 'PMX 顶点蒙皮权重无效')
    result = []
    for bone, weight in zip(ids, weights):
        # Unused BDEF4 / QDEF slots can have the sentinel -1.
        if bone == -1 and weight == 0:
            bone = 0
        require(bone >= 0, 'PMX 顶点引用了无效骨骼')
        result.extend((bone, weight / total))
    return result + [0, 0.0] * (4 - len(ids))


def _vertex(r, width, extra_uv, seen):
    x, y, z, nx, ny, nz, u, v = _floats(r, 8)
    if extra_uv:
        _floats(r, extra_uv * 4)
    weights = _weights(r, width, seen)
    _floats(r, 1)  # edge scale
    length = math.hypot(nx, ny, nz) or 1.0
    require(max(abs(u), abs(v)) <= 65536, 'PMX 贴图坐标超出范围')
    return [x, y, -z, nx / length, ny / length, -nz / length, u, v, *weights]


def _faces(r, width, vertices, warnings):
    count = r.u32()
    require(0 < count <= 540000 and count % 3 == 0, 'PMX 面索引必须为 3 的倍数，范围 3–540000')
    fmt = {1: '<3B', 2: '<3H', 4: '<3I'}[width]
    indices = []
    missing = {i: [0., 0., 0.] for i, v in enumerate(vertices) if not any(v[3:6])}
    # Reflecting Z reverses winding. Calculate area-weighted fallback normals
    # from the same winding the renderer will use.
    for a, c, b in struct.iter_unpack(fmt, r.bytes(count * width)):
        require(max(a, b, c) < len(vertices), 'PMX 面引用了不存在的顶点')
        indices.extend((a, b, c))
        if missing and (a in missing or b in missing or c in missing):
            p, q, s = vertices[a], vertices[b], vertices[c]
            x, y, z = (q[i] - p[i] for i in range(3))
            u, v, w = (s[i] - p[i] for i in range(3))
            for i in (a, b, c):
                if i in missing:
                    normal = missing[i]
                    normal[0] += y * w - z * v
                    normal[1] += z * u - x * w
                    normal[2] += x * v - y * u
    for i, normal in missing.items():
        length = math.hypot(*normal)
        vertices[i][3:6] = [n / length for n in normal] if length else [0., 1., 0.]
    if missing:
        warnings.append(f'已为 {len(missing)} 个缺少法线的顶点补全方向，孤立或退化面使用向上法线。')
    return indices


def _materials(r, width, encoding, faces):
    size = r.u32()
    require(size <= 4096, 'PMX 贴图表超过 4096 项')
    textures = [_name(r, encoding) for _ in range(size)]
    count = r.u32()
    require(1 <= count <= 256, 'PMX 材质数应为 1–256')
    materials = []
    for _ in range(count):
        r.text()
        r.text()
        rgba = [min(1., max(0., n)) for n in _floats(r, 4)]
        _floats(r, 7)
        r.u8()
        _floats(r, 5)
        texture = r.index(width)
        require(-1 <= texture < len(textures), 'PMX 漫反射贴图索引越界')
        r.index(width)  # sphere map
        r.u8()
        shared = r.u8()
        require(shared in (0, 1), 'PMX toon 贴图标志无效')
        r.index(1 if shared else width)
        r.text()
        n = r.u32()
        require(n % 3 == 0 and n <= faces, 'PMX 材质的面索引数无效')
        faces -= n
        if n:
            materials.append(dict(count=n, rgba=rgba, texture=textures[texture] if texture >= 0 else ''))
    require(faces == 0, 'PMX 材质未覆盖全部面')
    return materials


def _bones(r, width, encoding, vertices):
    count = r.u32()
    require(1 <= count <= 2048, 'PMX 骨骼数应为 1–2048')
    require(all(max(v[8::2]) < count for v in vertices), 'PMX 顶点引用的骨骼越界')
    bones, names = [], []
    for _ in range(count):
        names.append([_name(r, encoding), _name(r, encoding)])
        x, y, z = _floats(r, 3)
        parent = r.index(width)
        require(-1 <= parent < count, 'PMX 父骨骼索引越界')
        bones.append([parent, x, y, -z])
        r.i32()  # deformation layer
        flags = r.u16()
        if flags & 1:
            r.index(width)
        else:
            _floats(r, 3)
        if flags & 0x300:
            r.index(width)
            _floats(r, 1)
        if flags & 0x400:
            _floats(r, 3)
        if flags & 0x800:
            _floats(r, 6)
        if flags & 0x2000:
            r.i32()
        if flags & 0x20:
            r.index(width)
            r.u32()
            _floats(r, 1)
            links = r.u32()
            require(links <= count, 'PMX IK 链过长')
            for _ in range(links):
                r.index(width)
                if r.u8():
                    _floats(r, 6)
    # PMX allows child bones to precede their parents. Do not reorder indices.
    done = {-1}
    for i in range(count):
        path = set()
        while i not in done:
            require(i not in path, 'PMX 父骨骼存在循环引用')
            path.add(i)
            i = bones[i][0]
        done.update(path)
    return bones, names


def _fit(vertices, bones, height):
    # Vertices and bone pivots are absolute model-space coordinates.
    low = [min(v[i] for v in vertices) for i in range(3)]
    high = [max(v[i] for v in vertices) for i in range(3)]
    x0, y0, z0 = low
    x1, y1, z1 = high
    require(y1 > y0, 'PMX 顶点高度为零')
    scale = height / (y1 - y0)
    require(1e-10 <= scale <= 1e10, 'PMX 模型比例超出范围')
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    for rows, offset in ((vertices, 0), (bones, 1)):
        for row in rows:
            x, y, z = row[offset:offset + 3]
            pos = [(x - cx) * scale, (y - y0) * scale, (z - cz) * scale]
            require(max(map(abs, pos)) <= 4096, 'PMX 顶点或骨骼位置超出游戏范围')
            row[offset:offset + 3] = pos
    return scale


def read_mesh(data: bytes, height: float = 1.8) -> dict:
    """Read PMX geometry with feet on Y=0 and forward along game +Z."""
    require(type(height) in (int, float) and 0 < height <= 64, 'PMX 游戏身高应大于 0 且不超过 64')
    require(isinstance(data, bytes), '请选择二进制 PMX 文件')
    r = _Reader(data, 'PMX')
    require(r.bytes(4) == b'PMX ' and round(r.f32(), 3) in (2.0, 2.1), '仅支持 PMX 2.0 或 2.1')
    header = r.bytes(r.u8())
    require(len(header) >= 8 and header[0] in (0, 1) and header[1] <= 4
            and all(n in (1, 2, 4) for n in header[2:8]), '无效的 PMX 文件头')
    encoding = 'utf-8' if header[0] else 'utf-16-le'
    for _ in range(4):
        r.text()
    n = r.u32()
    require(1 <= n <= 120000, 'PMX 顶点数应为 1–120000')
    seen, warnings = set(), []
    vertices = [_vertex(r, header[5], header[1], seen) for _ in range(n)]
    indices = _faces(r, header[2], vertices, warnings)
    materials = _materials(r, header[3], encoding, len(indices))
    bones, names = _bones(r, header[5], encoding, vertices)
    scale = _fit(vertices, bones, height)
    # Only walk the unbounded inventory reader after checking the mesh limits.
    # It also validates the PMX tail (morphs through joints) for truncation.
    inventory = parse_pmx(data, 'PMX')
    for kind, name in ((3, 'SDEF'), (4, 'QDEF')):
        if kind in seen:
            warnings.append(f'{name} 顶点使用线性混合蒙皮 (LBS) 近似。')
    if header[1]:
        warnings.append('只使用第一套 UV 坐标。')
    if any(inventory[k] for k in ('morphs', 'ik_constraints', 'rigid_bodies', 'joints')):
        warnings.append('形态键、IK 求解与刚体物理未参与蒙皮。')
    return dict(vertices=vertices, indices=indices, bones=bones, names=names,
                materials=materials, scale=scale, warnings=warnings)
