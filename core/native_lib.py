"""Validate the prebuilt engine before copying it into a generated project."""
import hashlib
from .schema import require


def checked_binary(root):
    native = root/'native'
    dll = native/'factorybullet.dll'
    require(dll.is_file() and dll.resolve()==dll.absolute() and 0<dll.stat().st_size<=16*1024*1024,
            '缺少 Bullet 引擎或文件不合法')
    raw = dll.read_bytes()
    value = hashlib.sha256(raw).hexdigest()
    require(raw.startswith(b'MZ') and value==(native/'factorybullet.sha256').read_text('ascii').strip(),
            'Bullet 引擎摘要不一致，请恢复原文件')
    return raw,value
