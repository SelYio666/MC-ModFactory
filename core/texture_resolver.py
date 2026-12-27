"""Resolve material references inside a supplied file index, never on disk."""
import unicodedata
from .schema import require


def pick_texture(reference: str, model: str, paths: list[str]) -> str | None:
    def fold(value):
        return unicodedata.normalize('NFC',value).casefold()

    ref = reference.replace('\\','/')
    require(ref and ref.isprintable() and ':' not in ref and not ref.startswith('/')
            and not ref.endswith('/'), '贴图必须使用包内相对路径')
    parts = model.split('/')[:-1]
    for part in ref.split('/'):
        if part == '..':
            require(parts, '贴图路径超出素材包')
            parts.pop()
        elif part and part != '.':
            parts.append(part)
    require(parts and ref.split('/')[-1] not in ('.','..'), '贴图文件名无效')
    target = '/'.join(parts)
    if target in paths:
        return target
    matches = [p for p in paths if fold(p)==fold(target)]
    if not matches:
        leaf = fold(parts[-1])
        matches = [p for p in paths if fold(p.rsplit('/',1)[-1])==leaf]
    require(len(matches)<=1,'同名贴图不唯一，请修正包内路径 '+reference[:120])
    return matches[0] if matches else None
