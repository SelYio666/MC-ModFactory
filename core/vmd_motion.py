import math
import struct
import unicodedata

_FPS = 30.0
_MIN_DURATION = 1.0 / _FPS
_BONE_COUNT_OFFSET = 50
_BONE_DATA_OFFSET = 54
_BONE_RECORD_SIZE = 111
_MAX_BONE_KEYS = 60000
_MAX_FRAME = 18000
_BONE_RECORD = struct.Struct("<15sI3f4f64s")


def _normalize_name(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).split()).casefold()


def _decode_name(raw: bytes, record_number: int) -> str:
    raw = raw.split(b"\x00", 1)[0]
    try:
        return raw.decode("cp932")
    except UnicodeDecodeError as exc:
        raise ValueError(
            f"第 {record_number} 条骨骼关键帧的名称无法按 CP932 解码"
        ) from exc


def _validate_scale(scale: float) -> float:
    if isinstance(scale, bool):
        raise ValueError("scale 必须是有限正数")
    try:
        value = float(scale)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("scale 必须是有限正数") from exc
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError("scale 必须是有限正数")
    return value


def _build_pmx_index(names: list[list[str]], warnings: list[str]) -> dict[str, int]:
    index_by_name: dict[str, int] = {}
    duplicates: set[tuple[str, int]] = set()
    for index, pair in enumerate(names):
        if not isinstance(pair, (list, tuple)):
            raise ValueError(f"PMX 骨骼名称条目必须是名称数组：下标 {index}")
        for name in pair:
            if not isinstance(name, str):
                raise ValueError(f"PMX 骨骼名称必须是字符串：下标 {index}")
            key = _normalize_name(name)
            if not key:
                continue
            existing = index_by_name.get(key)
            if existing is None:
                index_by_name[key] = index
            elif existing != index and (key, index) not in duplicates:
                duplicates.add((key, index))
                warnings.append(
                    f"PMX 骨骼名称重复：“{name.strip()}”已指向多个下标，使用下标 {existing}"
                )
    return index_by_name


def _build_alias_index(aliases: dict[str, str] | None) -> dict[str, str]:
    if aliases is None:
        return {}
    if not isinstance(aliases, dict):
        raise ValueError("aliases 必须是 VMD 名称到 PMX 名称的映射")
    result: dict[str, str] = {}
    for source, target in aliases.items():
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError("aliases 的键和值必须是字符串")
        source_key = _normalize_name(source)
        target_key = _normalize_name(target)
        if source_key and target_key:
            result[source_key] = target_key
    return result


def read_motion(
    data: bytes,
    names: list[list[str]],
    scale: float,
    aliases: dict[str, str] | None = None, *, allow_empty=False,
) -> tuple[dict, list[str]]:
    from toolchain.tools.vmd_reader import parse_vmd

    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("VMD 数据必须是字节串")
    raw = bytes(data)
    if len(raw) < _BONE_DATA_OFFSET:
        raise ValueError("VMD 数据过短，缺少骨骼段")
    count = struct.unpack_from("<I", raw, _BONE_COUNT_OFFSET)[0]
    if count > _MAX_BONE_KEYS:
        raise ValueError(f"骨骼关键帧数量超过上限 {_MAX_BONE_KEYS}：{count}")
    bone_end = _BONE_DATA_OFFSET + count * _BONE_RECORD_SIZE
    if len(raw) < bone_end:
        raise ValueError("VMD 骨骼段数据不完整")

    parse_vmd(raw, "input.vmd")
    scale_value = _validate_scale(scale)
    warnings: list[str] = []
    pmx_index = _build_pmx_index(names, warnings)
    alias_index = _build_alias_index(aliases)

    frames_by_bone: dict[int, dict[int, list[float]]] = {}
    resolved: dict[str, tuple[int | None, str]] = {}
    unmatched: dict[str, str] = {}

    overwritten = 0
    for record_number, record in enumerate(
        _BONE_RECORD.iter_unpack(raw[_BONE_DATA_OFFSET:bone_end]), start=1
    ):
        raw_name, frame, px, py, pz, rx, ry, rz, rw, curve = record
        name = _decode_name(raw_name, record_number)

        if frame > _MAX_FRAME:
            raise ValueError(
                f"第 {record_number} 条骨骼关键帧的帧号超过上限 {_MAX_FRAME}：{frame}"
            )
        if not (math.isfinite(px) and math.isfinite(py) and math.isfinite(pz)):
            raise ValueError(f"第 {record_number} 条骨骼关键帧的坐标包含非法数值")
        if not (math.isfinite(rx) and math.isfinite(ry) and math.isfinite(rz) and math.isfinite(rw)):
            raise ValueError(f"第 {record_number} 条骨骼关键帧的旋转包含非法数值")

        qx = -rx
        qy = -ry
        qz = rz
        qw = rw
        norm = math.hypot(qx, qy, qz, qw)
        if not math.isfinite(norm) or norm == 0.0:
            raise ValueError(f"第 {record_number} 条骨骼关键帧的四元数无效")
        qx /= norm
        qy /= norm
        qz /= norm
        qw /= norm

        dx = px * scale_value
        dy = py * scale_value
        dz = -pz * scale_value
        if not all(math.isfinite(d) and abs(d)<=10_000_000 for d in (dx,dy,dz)):
            raise ValueError(f"第 {record_number} 条骨骼关键帧缩放后坐标溢出")

        key = _normalize_name(name)
        cached = resolved.get(key)
        if cached is None:
            target_key = alias_index.get(key, key)
            cached = (pmx_index.get(target_key), target_key)
            resolved[key] = cached
        bone_index, target_key = cached
        if bone_index is None:
            if key not in unmatched:
                display = name.strip() or "<空>"
                unmatched[key] = display
                if target_key != key:
                    warnings.append(
                        f"未匹配的 VMD 骨骼：{display}（别名目标不存在）"
                    )
                else:
                    warnings.append(f"未匹配的 VMD 骨骼：{display}")
            continue

        keys = frames_by_bone.setdefault(bone_index, {})
        if frame in keys:
            overwritten += 1
        keys[frame] = [
            frame / _FPS,
            dx,
            dy,
            dz,
            qx,
            qy,
            qz,
            qw,
        ]

        # Only nonlinear interpolation needs the VMD control bytes. Keep old linear keys compact.
        if any(curve[i]!=curve[i+4] or curve[i+8]!=curve[i+12] for i in range(4)):
            keys[frame].extend(min(b,127) for b in curve[:16])
    if overwritten:
        warnings.append(f'{overwritten} 个关键帧映射到相同骨骼和时间，保留最后一个。')
    if not frames_by_bone and not allow_empty:
        if unmatched:
            raise ValueError("VMD 骨骼全部未匹配 PMX 模型")
        raise ValueError("VMD 中没有骨骼关键帧")

    tracks: dict[str, list[list[float]]] = {}
    max_frame = 0
    for bone_index in sorted(frames_by_bone):
        frame_map = frames_by_bone[bone_index]
        tracks[str(bone_index)] = [frame_map[f] for f in sorted(frame_map)]
        max_frame = max(max_frame, max(frame_map))

    duration = max(_MIN_DURATION, max_frame / _FPS)
    return {"duration": duration, "tracks": tracks}, warnings
