"""Validate a generated clip before attaching it to a copy of its owner."""
from __future__ import annotations
import copy, json
from .models import check_keys
from typing import Any

__all__ = ["motion_spec", "apply_motion"]
SLOTS = ("idle", "walk", "attack", "dodge", "charge", "ultimate", "entry", "link")
POSE_BONES = ("head", "body", "right_arm", "left_arm", "right_leg", "left_leg")


def _ctx(owner: Any) -> tuple[bool, tuple[str, ...], tuple[str, ...]]:
    if not isinstance(owner, dict):
        raise ValueError("owner 必须是字典")
    is_char = "poses" in owner
    if owner.get("model") is not None:
        model = owner["model"]
        if not isinstance(model, dict):
            raise ValueError("model 必须是字典")
        bones = model.get("bones")
        if not isinstance(bones, list) or not bones:
            raise ValueError("model.bones 必须是非空列表")
        ids: list[str] = []
        for b in bones:
            bid = b.get("id") if isinstance(b, dict) else None
            if not isinstance(bid, str) or not bid or bid in ids:
                raise ValueError(f"骨骼 id 无效或重复 {bid!r}")
            ids.append(bid)
        return True, tuple(ids), SLOTS if is_char else SLOTS[:3]
    if not is_char:
        raise ValueError("生物必须有 model")
    if not isinstance(owner["poses"], dict):
        raise ValueError("poses 必须是字典")
    return False, POSE_BONES, SLOTS[:6]


def _check_slot(slots: tuple[str, ...], slot: Any) -> None:
    if not isinstance(slot, str) or slot not in slots:
        raise ValueError(f"无效动作槽 {slot!r}，可用 {'、'.join(slots)}")


def _validate(data: Any, has_model: bool, bones: tuple[str, ...]) -> dict:
    if not isinstance(data, dict):
        raise ValueError("动作数据必须是字典")
    chans = ("tracks", "positions", "scales") if has_model else ("tracks",)
    extra = set(data) - {"length", *chans}
    if extra:
        raise ValueError(f"未知字段 {'、'.join(sorted(map(str, extra)))}")
    if "length" not in data or "tracks" not in data:
        raise ValueError("缺少 length 或 tracks")
    length, max_len, max_fr = data["length"], (400 if has_model else 120), (64 if has_model else 16)
    if isinstance(length, bool) or not isinstance(length, int) or not 2 <= length <= max_len:
        raise ValueError(f"length 必须是 2..{max_len} 的整数")
    out: dict[str, Any] = {"length": length}
    total = 0
    for ch in chans:
        if ch not in data:
            continue
        if not isinstance(data[ch], dict):
            raise ValueError(f"{ch} 必须是字典")
        res: dict[str, list] = {}
        for bone, frames in data[ch].items():
            if bone not in bones:
                raise ValueError(f"{ch} 含未知骨骼 {bone!r}")
            if not isinstance(frames, list) or not 1 <= len(frames) <= max_fr:
                raise ValueError(f"{ch}.{bone} 帧数需为 1..{max_fr}")
            bounds = {"tracks": (-360,360) if has_model else (-180,180),
                      "positions": (-64,64), "scales": (0.01,8)}
            check_keys(frames,length,*bounds[ch],bone)
            res[bone] = copy.deepcopy(frames)
            total += 1
        out[ch] = res
    if total == 0:
        raise ValueError("动作为空")
    return out


def motion_spec(owner: Any, slot: Any) -> str:
    has_model, bones, slots = _ctx(owner)
    _check_slot(slots, slot)
    names = json.dumps(list(bones), ensure_ascii=False)
    if has_model:
        rule = ("字段仅限 length、tracks，可选 positions、scales，每通道每骨 1..64 帧，"
                "tracks 为旋转角度 ±360，positions 位移 ±64，scales 缩放 0.01..8，length 为 2..400 整数刻")
    else:
        rule = "字段仅限 length、tracks，每骨 1..16 帧，角度 ±180，length 为 2..120 整数刻"
    return (f"为动作槽「{slot}」生成动画，只输出 JSON 对象，不要解释。"
            f"格式 {{\"length\":整数刻,\"tracks\":{{骨名:[[刻,x,y,z],...]}}}}。{rule}。"
            f"刻为 0..length 内严格递增整数，数值必须是有限数字，骨名只能取 {names}，不得为空动作。")


def apply_motion(owner: Any, slot: Any, data: Any) -> dict:
    has_model, bones, slots = _ctx(owner)
    _check_slot(slots, slot)
    clip = _validate(data, has_model, bones)
    if has_model and not isinstance(owner["model"].get("clips", {}), (dict, type(None))):
        raise ValueError("model.clips 必须是字典")
    new = copy.deepcopy(owner)
    if has_model:
        if new["model"].get("clips") is None:
            new["model"]["clips"] = {}
        new["model"]["clips"][slot] = clip
    else:
        new["poses"][slot] = clip
    return new
