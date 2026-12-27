"""Conservative mapping from VMD fixed-width names to PMX indices."""
import re
import unicodedata
from typing import NamedTuple


def normalize(name):
    return ' '.join(unicodedata.normalize('NFKC', name).strip('\ufeff').split()).casefold()


# Only merge known anatomical spellings. In particular, hand != finger,
# center != root, arm != forearm, and an IK control != the bone it targets.
def _lexicon():
    table = {}
    for names in (
        ('全ての親', '全親', 'root', 'motherbone', '全亲'),
        ('センター', 'center', 'centre', '中心'), ('グルーブ', 'groove'),
        ('腰', 'waist'), ('上半身', 'upperbody'), ('上半身2', 'upperbody2'),
        ('上半身3', 'upperbody3'), ('下半身', 'lowerbody'),
        ('首', 'neck', '脖子'), ('頭', '头', 'head'), ('両目', '双眼', 'eyes')
    ):
        for label in names:
            table[label] = names[0]
    for side, long, short in (('左', 'left', 'l'), ('右', 'right', 'r')):
        for jp, variants in (
            ('目', ('eye', '眼')), ('肩', ('shoulder',)),
            ('腕', ('arm', 'upperarm', '上臂')), ('ひじ', ('elbow', '肘', 'lowerarm', 'forearm')),
            ('腕捩', ('armtwist', '腕捻')), ('手捩', ('wristtwist', '手捻')),
            ('手首', ('wrist', 'hand', '手腕')), ('足', ('leg', 'upperleg', 'thigh', '大腿')),
            ('ひざ', ('knee', '膝', 'lowerleg', '小腿')), ('足首', ('ankle', 'foot', '脚踝')),
            ('つま先', ('toe', 'toes', '脚尖')), ('足ik', ('legik', 'footik', 'ikleg')),
            ('つま先ik', ('toeik', 'iktoe')), ('足ik親', ('legikparent', 'legikp')),
        ):
            target = side + jp
            table[target] = target
            for variant in variants:
                if variant.isascii():
                    for suffix in (short, long):
                        table[suffix + variant] = table[variant + suffix] = target
                else:
                    table[side + variant] = target
        for finger, english, digits in (
            ('親指','thumb','012'), ('人指','index','123'), ('中指','middle','123'),
            ('薬指','ring','123'), ('小指','little','123'),
        ):
            for digit in digits:
                target = side + finger + digit
                table[target] = target
                if finger == '人指':
                    table[side + '人差指' + digit] = target
                for suffix in (short, long):
                    table[suffix + english + digit] = table[english + digit + suffix] = target
    return table


_ANATOMY = _lexicon()


def _semantic(key):
    # Namespace separators are explicit. Never infer a role from an arbitrary
    # trailing word (e.g. an equipment handle called "sword_hand_R").
    local = re.split('[:|]', key)[-1]
    return _ANATOMY.get(re.sub(r'[ ._\-]', '', local))


def spellings(field, width):
    """Prefer CP932; support Chinese exports, including a cut two-byte tail."""
    complete, cut = [], []
    for codec in ('cp932', 'gbk'):
        try:
            text = field.decode(codec)
        except UnicodeDecodeError as exc:
            if len(field) == width and exc.start == width - 1:
                cut.append(field[:-1].decode(codec))
        else:
            if text not in complete:
                complete.append(text)
    if not complete and not cut:
        raise ValueError('VMD 名称无法按 CP932 或 GBK 解码')
    return complete, cut


def _aliases(mapping):
    if mapping is None:
        return {}
    if not isinstance(mapping, dict):
        raise ValueError('骨骼映射应由 VMD 名和 PMX 名组成')
    result = {}
    for source, target in mapping.items():
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError('骨骼映射需要字符串')
        key, value = normalize(source), normalize(target)
        if not key or not value:
            raise ValueError('骨骼映射名称不能为空')
        if key in result and result[key] != value:
            raise ValueError(f'同一 VMD 名配置了多个不同的骨骼映射：{source[:40]}')
        result[key] = value
    return result


class Match(NamedTuple):
    index: int | None
    source: str
    priority: int
    detail: str = ''


def _register(table, key, index):
    # Bound memory and reporting work even for thousands of duplicate names.
    # Two witnesses suffice to prove ambiguity. Retain a third for diagnostics.
    candidates = table.setdefault(key, [])
    if len(candidates) < 3 and index not in candidates:
        candidates.append(index)


def _select(indices, source, priority):
    if len(indices) == 1:
        return Match(indices[0], source, priority)
    examples = '、'.join('#' + str(i) for i in indices)
    return Match(None, source, priority, f'候选不唯一，含 {examples}，请指定 PMX 名或 #下标')


class NameMatcher:
    """Index both language fields once. Identical labels on one bone count once."""
    def __init__(self, pairs, width=15, aliases=None, *, anatomy=True, eligible=None):
        self.width = width
        self.aliases = _aliases(aliases)
        self.full, self.prefix, self.semantic = {}, {}, {}
        self.indices = set()
        self.cache = {}
        for i, pair in enumerate(pairs):
            if eligible is not None and i not in eligible:
                continue
            if not isinstance(pair, (list, tuple)) or not all(isinstance(n, str) for n in pair):
                raise ValueError(f'无效的 PMX 名称数组，下标 {i}')
            self.indices.add(i)
            for name in pair:
                key = normalize(name)
                if not key:
                    continue
                _register(self.full, key, i)
                role = _semantic(key) if anatomy else None
                if role:
                    _register(self.semantic, role, i)
                for codec in ('cp932', 'gbk'):
                    try:
                        raw = name.encode(codec)
                    except UnicodeEncodeError:
                        continue
                    if len(raw) > width:
                        short = raw[:width]
                        _register(self.prefix, short, i)
                        try:
                            label = short.decode(codec)
                        except UnicodeDecodeError:
                            # Some exporters stop before splitting a character.
                            short = short[:-1]
                            label = short.decode(codec)
                            _register(self.prefix, short, i)
                        _register(self.prefix, (len(short), normalize(label)), i)

    def resolve(self, field):
        field = field.split(b'\0', 1)[0]
        if field not in self.cache:
            self.cache[field] = self._resolve(field)
        return self.cache[field]

    def _resolve(self, field):
        complete, cut = spellings(field, self.width)
        for name in complete + cut:
            target = self.aliases.get(normalize(name))
            if target is None:
                continue
            if re.fullmatch(r'#[0-9]{1,4}', target):
                index = int(target[1:])
                if index in self.indices:
                    return Match(index, name, 4)
            elif target in self.full:
                return _select(self.full[target], name, 4)
            return Match(None, name, 4, '别名目标不存在')
        for name in complete:
            exact = self.full.get(normalize(name))
            if exact:
                return _select(exact, name, 3)
        display = (complete or cut)[0].strip() or '<空>'
        # Preserve the byte count so short accidental substrings cannot match.
        # Prefer the actual bytes for a cut lead byte; a decoded prefix has
        # already lost that last byte's disambiguating information.
        if field in self.prefix:
            return _select(self.prefix[field], display, 2)
        for name in complete:
            prefix = self.prefix.get((len(field), normalize(name)))
            if prefix:
                return _select(prefix, name, 2)
        for name in complete:
            semantic = self.semantic.get(_semantic(normalize(name)))
            if semantic:
                return _select(semantic, name, 1)
        return Match(None, display, 0)


def right_hand(names):
    match = NameMatcher(names).semantic.get('右手首', ())
    return match[0] if len(match) == 1 else None
