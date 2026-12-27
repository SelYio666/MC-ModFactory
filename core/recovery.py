"""MC-ModFactory V2.3 Beta：项目配置历史恢复（只读，只恢复 project.json）。"""
from __future__ import annotations

import os
import re
import stat
from datetime import datetime
from pathlib import Path

from .schema import read, require, validate

__all__ = ["list_backups", "load_backup"]

KEY_RE = re.compile(r"(\d{8}-\d{6})-[0-9a-f]{8}")
MAX_BYTES = 12 * 1024 * 1024
LIMIT = 40
SECTIONS = ("items", "blocks", "recipes", "characters", "weapons", "armor", "mobs")
_REPARSE = 0x400  # Windows FILE_ATTRIBUTE_REPARSE_POINT（联接点等）


def _stamp(key: object) -> datetime:
    m = KEY_RE.fullmatch(key) if isinstance(key, str) else None
    require(m is not None, "备份编号格式不正确")
    try:
        return datetime.strptime(m.group(1), "%Y%m%d-%H%M%S")
    except ValueError:
        raise ValueError("备份编号中的日期无效") from None


def _plain(path: Path, want_dir: bool) -> os.stat_result:
    try:
        st = os.lstat(path)
    except OSError:
        raise ValueError(f"找不到备份：{path.name}") from None
    linked = stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & _REPARSE
    require(not linked, f"拒绝链接：{path.name}")
    kind = stat.S_ISDIR(st.st_mode) if want_dir else stat.S_ISREG(st.st_mode)
    require(kind, f"{path.name} 不是{'文件夹' if want_dir else '普通文件'}")
    return st


def _locate(folder: Path, key: str) -> Path:
    _stamp(key)
    history = Path(folder).resolve(strict=True) / "history"
    _plain(history, True)
    _plain(history / key, True)
    file = history / key / "project.json"
    st = _plain(file, False)
    require(st.st_nlink <= 1, "拒绝硬链接的备份文件")
    require(file.resolve(strict=True) == file, "备份路径越界")
    require(st.st_size <= MAX_BYTES, "备份文件超过 12 MiB")
    return file


def _load(folder: Path, key: str) -> dict:
    file = _locate(folder, key)
    try:
        doc = read(file)
    except OSError:
        raise ValueError("备份文件无法读取") from None
    require(isinstance(doc, dict), "备份内容不是项目配置")
    require(doc.get("id")==Path(folder).name, "备份不属于当前项目")
    for name in SECTIONS:
        require(isinstance(doc.get(name, []), list), f"备份中的 {name} 已损坏")
    return doc


def list_backups(folder: Path) -> list[dict]:
    try:
        history = Path(folder).resolve(strict=True) / "history"
        _plain(history, True)
        names = sorted((n for n in os.listdir(history) if KEY_RE.fullmatch(n)),
                       key=lambda n:(n[:15], (history/n).lstat().st_mtime_ns), reverse=True)
    except (OSError, ValueError):
        return []
    out: list[dict] = []
    for key in names:
        if len(out) >= LIMIT:
            break
        try:
            when = _stamp(key)
            doc = _load(folder, key)
        except (OSError, ValueError, TypeError, RecursionError):
            continue  # 缺损或可疑的备份直接略过
        out.append({
            "key": key,
            "date": f"{when.year}年{when.month}月{when.day}日 {when:%H:%M:%S}",
            "name": str(doc.get("name", "")),
            "version": str(doc.get("version", "")),
            "count": sum(len(doc.get(s, [])) for s in SECTIONS),
        })
    return out


def load_backup(folder: Path, key: str) -> dict:
    doc = _load(folder, key)
    validate(doc, Path(folder).name)  # 全量校验，含拒绝其它项目的备份
    return doc
