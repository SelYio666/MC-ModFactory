"""Reader for Vocaloid Motion Data (VMD) version 0002 files."""

from __future__ import annotations

import struct

_SIGNATURE = b"Vocaloid Motion Data 0002"
_SIGNATURE_SIZE = 30
_MODEL_NAME_SIZE = 20
_PREAMBLE_SIZE = _SIGNATURE_SIZE + _MODEL_NAME_SIZE

_BONE_NAME_SIZE = 15
_BONE_RECORD_SIZE = 111
_MORPH_NAME_SIZE = 15
_MORPH_RECORD_SIZE = 23
_CAMERA_RECORD_SIZE = 61
_LIGHT_RECORD_SIZE = 28
_SHADOW_RECORD_SIZE = 9
_IK_HEADER_SIZE = 9
_IK_NAME_SIZE = 20
_IK_ENTRY_SIZE = 21

_U32 = struct.Struct("<I")


def _error(path: str, message: str) -> ValueError:
    return ValueError(f"{path}: {message}")


def _decode_shift_jis(raw: bytes, path: str, what: str) -> str:
    end = raw.find(b"\x00")
    if end != -1:
        raw = raw[:end]
    try:
        return raw.decode("cp932")
    except UnicodeDecodeError as exc:
        raise _error(
            path,
            f"invalid Shift-JIS in {what} at string byte {exc.start}",
        ) from exc


def _require(data: bytes, offset: int, needed: int, path: str, what: str) -> None:
    if needed < 0 or offset < 0 or offset + needed > len(data):
        available = max(0, len(data) - offset)
        raise _error(
            path,
            f"truncated VMD in {what}: need {needed} byte(s) at offset "
            f"{offset}, {available} available",
        )


def _read_u32(data: bytes, offset: int, path: str, what: str) -> tuple[int, int]:
    if offset == len(data) and what != "bone record count":
        return 0, offset  # Older writers omit whole trailing sections
    _require(data, offset, 4, path, what)
    return _U32.unpack_from(data, offset)[0], offset + 4


def _check_records(
    data: bytes,
    offset: int,
    count: int,
    record_size: int,
    path: str,
    section: str,
) -> None:
    needed = count * record_size
    available = len(data) - offset
    if needed > available:
        raise _error(
            path,
            f"truncated VMD {section} section: {count} record(s) of "
            f"{record_size} bytes need {needed} bytes at offset {offset}, "
            f"{available} available",
        )


def parse_vmd(data: bytes, path: str) -> dict:
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes-like")
    if not isinstance(data, bytes):
        data = bytes(data)

    path_text = str(path)

    if len(data) < _PREAMBLE_SIZE:
        raise _error(
            path_text,
            f"truncated VMD header: need {_PREAMBLE_SIZE} bytes, got {len(data)}",
        )

    signature = data[:_SIGNATURE_SIZE].split(b"\x00",1)[0]
    if signature != _SIGNATURE:
        raise _error(path_text, f"unsupported VMD signature {signature!r}")

    model_name = _decode_shift_jis(
        data[_SIGNATURE_SIZE:_PREAMBLE_SIZE],
        path_text,
        "model name",
    )
    offset = _PREAMBLE_SIZE

    bone_count, offset = _read_u32(data, offset, path_text, "bone record count")
    _check_records(data, offset, bone_count, _BONE_RECORD_SIZE, path_text, "bone")

    track_counts: dict[str, int] = {}
    frame_start: int | None = None
    frame_end: int | None = None

    for index in range(bone_count):
        record = offset + index * _BONE_RECORD_SIZE
        name = _decode_shift_jis(
            data[record:record + _BONE_NAME_SIZE],
            path_text,
            f"bone track name (record {index})",
        )
        frame = _U32.unpack_from(data, record + _BONE_NAME_SIZE)[0]
        track_counts[name] = track_counts.get(name, 0) + 1

        if frame_start is None or frame < frame_start:
            frame_start = frame
        if frame_end is None or frame > frame_end:
            frame_end = frame

    offset += bone_count * _BONE_RECORD_SIZE

    morph_count, offset = _read_u32(data, offset, path_text, "morph record count")
    _check_records(data, offset, morph_count, _MORPH_RECORD_SIZE, path_text, "morph")

    for index in range(morph_count):
        record = offset + index * _MORPH_RECORD_SIZE
        _decode_shift_jis(
            data[record:record + _MORPH_NAME_SIZE],
            path_text,
            f"morph track name (record {index})",
        )

    offset += morph_count * _MORPH_RECORD_SIZE

    camera_count, offset = _read_u32(data, offset, path_text, "camera record count")
    _check_records(data, offset, camera_count, _CAMERA_RECORD_SIZE, path_text, "camera")
    offset += camera_count * _CAMERA_RECORD_SIZE

    light_count, offset = _read_u32(data, offset, path_text, "light record count")
    _check_records(data, offset, light_count, _LIGHT_RECORD_SIZE, path_text, "light")
    offset += light_count * _LIGHT_RECORD_SIZE

    shadow_count, offset = _read_u32(
        data,
        offset,
        path_text,
        "self-shadow record count",
    )
    _check_records(
        data,
        offset,
        shadow_count,
        _SHADOW_RECORD_SIZE,
        path_text,
        "self-shadow",
    )
    offset += shadow_count * _SHADOW_RECORD_SIZE

    ik_count, offset = _read_u32(data, offset, path_text, "IK record count")
    _check_records(data, offset, ik_count, _IK_HEADER_SIZE, path_text, "IK")

    for index in range(ik_count):
        _require(
            data,
            offset,
            _IK_HEADER_SIZE,
            path_text,
            f"IK record {index} header",
        )
        ik_entry_count = _U32.unpack_from(data, offset + 5)[0]
        offset += _IK_HEADER_SIZE

        _check_records(
            data,
            offset,
            ik_entry_count,
            _IK_ENTRY_SIZE,
            path_text,
            f"IK record {index} entries",
        )

        for entry_index in range(ik_entry_count):
            entry = offset + entry_index * _IK_ENTRY_SIZE
            _decode_shift_jis(
                data[entry:entry + _IK_NAME_SIZE],
                path_text,
                f"IK bone name (record {index}, entry {entry_index})",
            )

        offset += ik_entry_count * _IK_ENTRY_SIZE

    return {
        "format": "vmd",
        "model_name": model_name,
        "motion_records": bone_count,
        "animation_tracks": len(track_counts),
        "frame_start": frame_start,
        "frame_end": frame_end,
        "tracks": [
            {"name": name, "keyframes": count}
            for name, count in track_counts.items()
        ],
        "morph_records": morph_count,
        "camera_records": camera_count,
        "light_records": light_count,
        "shadow_records": shadow_count,
        "ik_records": ik_count,
        "trailing_bytes": len(data) - offset,
    }
