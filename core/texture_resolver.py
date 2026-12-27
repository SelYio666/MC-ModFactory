"""Resolve material references inside a supplied file index, never on disk."""
import re
import unicodedata
from .schema import require


_TEXTURE_EXTENSIONS = frozenset({
    'png', 'jpg', 'jpeg', 'bmp', 'tga', 'webp', 'tif', 'tiff', 'dds',
})
_EXPORT_SUFFIX_RE = re.compile(r'(?:\.\d{3})+$')
_COLOR_SUFFIX_RE = re.compile(r'(?:[-_](?:diffuse|albedo|basecolor))+$')
_ZIP_CODECS = ('cp932', 'gbk')


def _fold(value: str) -> str:
    return unicodedata.normalize('NFC', value).casefold()


def _target_parts(reference: str, model: str) -> tuple[str, ...]:
    ref = reference.replace('\\', '/')
    require(ref and ref.isprintable() and ':' not in ref and not ref.startswith('/')
            and not ref.endswith('/'), '贴图必须使用包内相对路径')
    parts = model.split('/')[:-1]
    for part in ref.split('/'):
        if part == '..':
            require(parts, '贴图路径超出素材包')
            parts.pop()
        elif part and part != '.':
            parts.append(part)
    require(parts and ref.split('/')[-1] not in ('.', '..'), '贴图文件名无效')
    return tuple(parts)


def pick_texture(reference: str, model: str, paths: list[str]) -> str | None:
    parts = list(_target_parts(reference, model))
    target = '/'.join(parts)
    if target in paths:
        return target
    matches = [p for p in paths if _fold(p) == _fold(target)]
    if not matches:
        leaf = _fold(parts[-1])
        matches = [p for p in paths if _fold(p.rsplit('/', 1)[-1]) == leaf]
    require(len(matches) <= 1, '同名贴图不唯一，请修正包内路径 ' + reference[:120])
    return matches[0] if matches else None


def _undecode_zip(value: str, codec: str) -> str | None:
    try:
        decoded = value.encode('cp437').decode(codec)
    except (UnicodeEncodeError, UnicodeDecodeError):
        return None
    return decoded if decoded != value else None


def _dir_suffix_score(target_parts: tuple[str, ...],
                      candidate_parts: tuple[str, ...]) -> int:
    count = 0
    limit = min(len(target_parts), len(candidate_parts)) - 1
    while count < limit and target_parts[-2 - count] == candidate_parts[-2 - count]:
        count += 1
    return count


def _select_candidate(candidates: list[tuple[str, tuple[str, ...], str | None]],
                      target_parts: tuple[str, ...], reference: str
                      ) -> tuple[str, tuple[str, ...], str | None, bool] | None:
    best: dict[str, tuple[int, tuple[str, ...], str | None]] = {}
    for path, parts, codec in candidates:
        score = _dir_suffix_score(target_parts, parts)
        current = best.get(path)
        if current is None or score > current[0]:
            best[path] = (score, parts, codec)
    if not best:
        return None
    if len(best) == 1:
        path, (_, parts, codec) = next(iter(best.items()))
        return path, parts, codec, False
    max_score = max(item[0] for item in best.values())
    winners = [path for path, item in best.items() if item[0] == max_score]
    if max_score >= 1 and len(winners) == 1:
        path = winners[0]
        _, parts, codec = best[path]
        return path, parts, codec, True
    raise ValueError('同名贴图不唯一，请修正包内路径 ' + reference[:120])


_NON_COLOR = re.compile(r'(?:^|[-_. ])(?:n|norm|normal|normalmap|bump|s|spec|specular|roughness|metallic|ao)$')
_STAGES = ('同名文件', '全半角', '扩展名变化', '导出后缀', '颜色贴图后缀', '分隔符', 'ZIP 文件名编码')


def _key(name, stage):
    if not stage:
        return tuple(_fold(name).split('/'))
    parts = unicodedata.normalize('NFKC',name).casefold().replace('\\','/').split('/')
    if stage>=2:
        leaf = _EXPORT_SUFFIX_RE.sub('',parts[-1]) if stage>=3 else parts[-1]
        stem, _, ext = leaf.rpartition('.')
        if not stem or ext not in _TEXTURE_EXTENSIONS:
            return None
        if stage>=3:
            stem = _EXPORT_SUFFIX_RE.sub('',stem)
        if stage>=4:
            stem = _COLOR_SUFFIX_RE.sub('',stem)
        if _NON_COLOR.search(stem):
            return None
        if stage>=5:
            stem = re.sub(r'[-_ ]+', '', stem)
        if not stem:
            return None
        parts[-1] = stem
    return tuple(parts)


class TextureIndex:
    """One conversion owns its name index. No disk reads or cross-project cache."""
    def __init__(self, paths):
        self.paths = set(paths)
        self.profiles = {}

    def _profile(self, stage):
        if stage not in self.profiles:
            index = {}
            for path in self.paths:
                for codec in (_ZIP_CODECS if stage==6 else (None,)):
                    name = _undecode_zip(path,codec) if codec else path
                    if name:
                        parts = _key(name,stage)
                        if parts:
                            index.setdefault(parts[-1],[]).append((path,parts,codec))
            self.profiles[stage] = index
        return self.profiles[stage]

    def resolve(self, reference, model, repair=True):
        parts = _target_parts(reference,model)
        target = '/'.join(parts)
        if target in self.paths:
            return target, ''
        for level,reason in enumerate(_STAGES if repair else _STAGES[:1]):
            key = _key(target,level)
            if key is None:
                continue
            candidates = self._profile(level).get(key[-1],())
            exact = [r for r in candidates if r[1]==key]
            selected = _select_candidate(exact or candidates,key,reference)
            if selected:
                path, _, codec, unique = selected
                if level==0 and exact:
                    return path,''
                if codec:
                    reason += ' '+codec.upper()
                if unique:
                    reason += ' · 目录后缀'
                return path,reason
        return None,''


def resolve_texture(reference, model, paths, repair=True):
    return TextureIndex(paths).resolve(reference,model,repair)
