import math
import struct

from .mmd_match import NameMatcher, normalize

_FPS = 30.0
_MIN_DURATION = 1.0 / _FPS
_BONE_COUNT_OFFSET = 50
_BONE_DATA_OFFSET = 54
_BONE_RECORD_SIZE = 111
_MAX_BONE_KEYS = 60000
_MAX_FRAME = 18000
_BONE_RECORD = struct.Struct("<15sI3f4f64s")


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


def read_motion(
    data: bytes,
    names: list[list[str]],
    scale: float,
    aliases: dict[str, str] | None = None, *, allow_empty=False, diagnostics=None,
) -> tuple[dict, list[str]]:
    """Keep the bone-only public API while validating every trailing section."""
    from .mmd_sections import motion_extras
    anim, notes = read_bones(data, names, scale, aliases, allow_empty=allow_empty, diagnostics=diagnostics)
    motion_extras(bytes(data), [], names, aliases)
    return anim, notes


def read_bones(data, names, scale, aliases, *, allow_empty, diagnostics=None):
    """Decode bone records. Callers also validate the model and auxiliary tables."""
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

    scale_value = _validate_scale(scale)
    warnings: list[str] = []
    matcher = NameMatcher(names, aliases=aliases)
    frames_by_bone: dict[int, dict[int, list[float]]] = {}
    owners, unmatched, conflicts = {}, {}, set()
    missing_keys, repeated = set(), set()
    blocked = set()
    overwritten = 0
    for record_number, record in enumerate(
        _BONE_RECORD.iter_unpack(raw[_BONE_DATA_OFFSET:bone_end]), start=1
    ):
        raw_name, frame, px, py, pz, rx, ry, rz, rw, curve = record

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

        match = matcher.resolve(raw_name)
        bone_index = match.index
        if bone_index is None:
            label = raw_name.split(b'\0', 1)[0]
            unmatched[label] = match
            if (label, frame) in missing_keys:
                repeated.add(label)
            missing_keys.add((label, frame))
            continue

        # Never interleave two unrelated source tracks. Prefer an explicit
        # manual mapping over exact names, then unique prefixes, then aliases.
        old = owners.get(bone_index)
        if old and normalize(old.source) != normalize(match.source):
            conflicts.add(bone_index)
            if match.priority < old.priority:
                continue
            frames_by_bone.pop(bone_index, None)
            if match.priority == old.priority:
                blocked.add(bone_index)
                continue
            blocked.discard(bone_index)
        if bone_index in blocked:
            continue
        owners[bone_index] = match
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
    for label, match in unmatched.items():
        reason = match.detail
        if label in repeated:
            reason += '，同帧有多条同名记录，请在源文件中区分骨名后重新导出'
        elif match.candidates:
            reason += '，请指定 PMX 名或 #下标'
        elif len(label) == matcher.width and not match.priority:
            reason += '，骨名已满 15 字节，可能被截断'
        warnings.append(f'未匹配的 VMD 骨骼：{match.source}（{reason}）')
        if diagnostics is not None:
            diagnostics.append(dict(source=match.source, reason=reason,
                                    candidates=[dict(index=i, names=list(names[i])) for i in match.candidates]))
    if conflicts:
        warnings.append(f'{len(conflicts)} 根骨骼有多条源轨，已优先使用明确映射或完整名称。'
                        f'其中 {len(blocked)} 根同优先级冲突，已跳过。')
    for priority, kind in ((2, '截断名'), (1, '标准骨名或命名空间')):
        fixed = [o.source for i, o in owners.items() if o.priority == priority and i not in blocked]
        if fixed:
            warnings.append(f'按{kind}自动匹配 {len(fixed)} 根骨骼，含 ' + '、'.join(fixed[:4]))
    if overwritten:
        warnings.append(f'{overwritten} 个关键帧映射到相同骨骼和时间，保留最后一个。')
    if not frames_by_bone and not allow_empty:
        if warnings:
            raise ValueError("VMD 骨骼全部未匹配 PMX 模型。" + warnings[0])
        raise ValueError("VMD 中没有骨骼关键帧")

    tracks: dict[str, list[list[float]]] = {}
    max_frame = 0
    for bone_index in sorted(frames_by_bone):
        frame_map = frames_by_bone[bone_index]
        tracks[str(bone_index)] = [frame_map[f] for f in sorted(frame_map)]
        max_frame = max(max_frame, max(frame_map))

    duration = max(_MIN_DURATION, max_frame / _FPS)
    return {"duration": duration, "tracks": tracks}, warnings
