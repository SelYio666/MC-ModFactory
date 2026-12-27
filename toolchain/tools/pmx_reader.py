"""Read PMX 2.0/2.1 through the joint table. Soft bodies are not inventoried."""
import struct
from typing import Any


class ManifestError(ValueError):
    pass


class _Reader:
    def __init__(self, data: bytes, label: str):
        self.data = data
        self.label = label
        self.offset = 0

    def _read(self, size: int) -> bytes:
        if size < 0 or self.offset + size > len(self.data):
            raise ManifestError(f"truncated {self.label} at offset {self.offset}")
        value = self.data[self.offset:self.offset + size]
        self.offset += size
        return value

    def bytes(self, size: int) -> bytes:
        return self._read(size)

    def unpack(self, fmt: str) -> Any:
        size = struct.calcsize(fmt)
        return struct.unpack("<" + fmt, self._read(size))[0]

    def u8(self) -> int:
        return self.unpack("B")

    def i8(self) -> int:
        return self.unpack("b")

    def u16(self) -> int:
        return self.unpack("H")

    def u32(self) -> int:
        return self.unpack("I")

    def i32(self) -> int:
        return self.unpack("i")

    def f32(self) -> float:
        return self.unpack("f")

    def skip_f32(self, count: int) -> None:
        self._read(4 * count)

    def text(self) -> bytes:
        length = self.i32()
        if length < 0:
            raise ManifestError(f"negative text length in {self.label}")
        return self._read(length)

    def index(self, size: int) -> int:
        if size == 1:
            return self.i8()
        if size == 2:
            return self.unpack("h")
        if size == 4:
            return self.unpack("i")
        raise ManifestError(f"unsupported PMX index size {size} in {self.label}")


def _skip_vertex(reader: _Reader, bone_size: int, additional_uv: int) -> None:
    reader.skip_f32(3 + 3 + 2 + additional_uv * 4)
    deform = reader.u8()
    if deform == 0:
        reader.index(bone_size)
    elif deform == 1:
        reader.index(bone_size)
        reader.index(bone_size)
        reader.f32()
    elif deform in (2, 4):
        for _ in range(4):
            reader.index(bone_size)
        reader.skip_f32(4)
    elif deform == 3:
        reader.index(bone_size)
        reader.index(bone_size)
        reader.f32()
        reader.skip_f32(3 + 3 + 3)
    else:
        raise ManifestError(f"unsupported PMX vertex deform type {deform} in {reader.label}")
    reader.f32()


def _skip_morph(reader: _Reader, morph_size: int, bone_size: int, rigid_size: int, vertex_size=1, material_size=1) -> None:
    reader.text()
    reader.text()
    reader.u8()
    morph_type = reader.u8()
    count = reader.u32()
    if morph_type == 0:
        for _ in range(count):
            reader.index(morph_size)
            reader.f32()
    elif morph_type == 1:
        for _ in range(count):
            reader.index(vertex_size)
            reader.skip_f32(3)
    elif morph_type == 2:
        for _ in range(count):
            reader.index(bone_size)
            reader.skip_f32(3 + 4)
    elif 3 <= morph_type <= 7:
        for _ in range(count):
            reader.index(vertex_size)
            reader.skip_f32(4)
    elif morph_type == 8:
        for _ in range(count):
            reader.index(material_size)
            reader.u8()
            reader.skip_f32(4 + 3 + 1 + 3 + 4 + 1 + 4 + 4 + 4)
    elif morph_type == 9:
        for _ in range(count):
            reader.index(morph_size)
            reader.f32()
    elif morph_type == 10:
        for _ in range(count):
            reader.index(rigid_size)
            reader.u8()
            reader.skip_f32(3 + 3)
    else:
        raise ManifestError(f"unsupported PMX morph type {morph_type} in {reader.label}")


def parse_pmx(data: bytes, path: str) -> dict[str, Any]:
    reader = _Reader(data, path)
    if reader.bytes(4) != b"PMX ":
        raise ManifestError(f"invalid PMX signature in {path}")
    version = round(reader.f32(), 3)
    if version not in (2.0, 2.1):
        raise ManifestError(f"unsupported PMX version in {path}")
    header_size = reader.u8()
    header = reader.bytes(header_size)
    if len(header) < 8:
        raise ManifestError(f"PMX header is too short in {path}")
    if header[0] not in (0,1) or any(size not in (1,2,4) for size in header[2:8]):
        raise ManifestError(f"invalid PMX header in {path}")
    encoding = "utf-8" if header[0] else "utf-16-le"
    vertex_size, texture_size, material_size = header[2:5]
    bone_size = header[5]
    morph_size = header[6]
    rigid_size = header[7]
    additional_uv = header[1]
    if additional_uv > 4:
        raise ManifestError(f"unsupported PMX additional UV count {additional_uv} in {path}")

    for _ in range(4):
        reader.text()

    vertices = reader.u32()
    for _ in range(vertices):
        _skip_vertex(reader, bone_size, additional_uv)

    faces = reader.u32()
    if faces % 3:
        raise ManifestError("face index count must be divisible by three")
    indices = reader.bytes(faces * vertex_size)
    fmt = {1:"<B", 2:"<H", 4:"<I"}[vertex_size]
    if any(i >= vertices for i, in struct.iter_unpack(fmt,indices)):
        raise ManifestError("invalid face index")
    textures = [reader.text().decode(encoding, errors="replace").rstrip("\0") for _ in range(reader.u32())]
    materials = reader.u32()
    face_vertices = 0
    for _ in range(materials):
        reader.text()
        reader.text()
        reader.skip_f32(4 + 3 + 1 + 3)
        reader.u8()
        reader.skip_f32(4 + 1)
        reader.index(texture_size)
        reader.index(texture_size)
        reader.u8()
        toon_flag = reader.u8()
        reader.index(1 if toon_flag else texture_size)
        reader.text()
        face_vertices += reader.u32()

    if face_vertices != faces:
        raise ManifestError(f"material / face mismatch in {path}")

    bones = reader.u32()
    ik_constraints = 0
    for _ in range(bones):
        reader.text()
        reader.text()
        reader.skip_f32(3)
        reader.index(bone_size)
        reader.i32()
        flags = reader.u16()
        if flags & 0x0001:
            reader.index(bone_size)
        else:
            reader.skip_f32(3)
        if flags & 0x0300:
            reader.index(bone_size)
            reader.f32()
        if flags & 0x0400:
            reader.skip_f32(3)
        if flags & 0x0800:
            reader.skip_f32(6)
        if flags & 0x2000:
            reader.u32()
        if flags & 0x0020:
            ik_constraints += 1
            reader.index(bone_size)
            reader.u32()
            reader.f32()
            links = reader.u32()
            for _ in range(links):
                reader.index(bone_size)
                has_limit = reader.u8()
                if has_limit:
                    reader.skip_f32(6)

    morphs = reader.u32()
    for _ in range(morphs):
        _skip_morph(reader, morph_size, bone_size, rigid_size, vertex_size, material_size)

    display_frames = reader.u32()
    for _ in range(display_frames):
        reader.text()
        reader.text()
        reader.u8()
        elements = reader.u32()
        for _ in range(elements):
            target = reader.u8()
            reader.index(bone_size if target == 0 else morph_size)

    rigid_bodies = reader.u32()
    for _ in range(rigid_bodies):
        reader.text()
        reader.text()
        reader.index(bone_size)
        reader.u8()
        reader.u16()
        reader.u8()
        reader.skip_f32(3 + 3 + 3 + 5)
        reader.u8()

    joints = reader.u32()
    for _ in range(joints):
        reader.text()
        reader.text()
        reader.u8()
        reader.index(rigid_size)
        reader.index(rigid_size)
        reader.skip_f32(3 + 3 + 3 + 3 + 3 + 3 + 3 + 3)

    return {
        "format": "pmx",
        "texture_paths": textures,
        "vertices": vertices,
        "triangles": face_vertices // 3,
        "materials": materials,
        "morphs": morphs,
        "bones": bones,
        "ik_constraints": ik_constraints,
        "rigid_bodies": rigid_bodies,
        "joints": joints,
    }
