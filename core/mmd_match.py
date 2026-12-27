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
        ('全ての親', '全親', 'root', 'motherbone', '全亲', '总亲', '總親'),
        ('センター', 'center', 'centre', '中心', '中心骨'), ('グルーブ', 'groove'),
        ('腰', 'waist'), ('上半身', 'upperbody'), ('上半身2', 'upperbody2'),
        ('上半身3', 'upperbody3'), ('下半身', 'lowerbody'),
        ('首', 'neck', '脖子', '颈', '頸'), ('頭', '头', 'head'),
        ('両目', '双眼', '雙眼', 'eyes', 'botheyes')
    ):
        for label in names:
            table[label] = names[0]
    for side, long, short in (('左', 'left', 'l'), ('右', 'right', 'r')):
        for jp, variants in (
            ('目', ('eye', '眼')), ('肩', ('shoulder', '肩膀')),
            ('肩p', ('shoulderp',)), ('肩c', ('shoulderc',)),
            ('腕', ('arm', 'upperarm', '上臂')), ('ひじ', ('elbow', '肘', '手肘', '前臂', 'lowerarm', 'forearm')),
            ('手首', ('wrist', 'hand', '手腕')), ('足', ('leg', 'upperleg', 'upleg', 'thigh', '大腿')),
            ('ひざ', ('knee', '膝', '膝盖', '膝蓋', 'lowerleg', 'calf', '小腿')),
            ('足首', ('ankle', 'foot', '脚踝', '腳踝')),
            ('つま先', ('toe', 'toes', '脚尖', '腳尖')), ('足先ex', ('toe2', 'toeex')),
            ('足d', ('legd',)), ('ひざd', ('kneed', '膝d')), ('足首d', ('ankled',)),
            ('足ik', ('legik', 'footik', 'ikleg', 'ikfoot', '脚ik', '腳ik')),
            ('つま先ik', ('toeik', 'iktoe', '脚尖ik', '腳尖ik')),
            ('足ik親', ('legikparent', 'legikp', 'footikparent', '足ik亲', '脚ik亲', '腳ik親')),
        ):
            target = side + jp
            table[target] = target
            for variant in variants:
                if variant.isascii():
                    for suffix in (short, long):
                        table[suffix + variant] = table[variant + suffix] = target
                else:
                    table[side + variant] = target
        # Keep joint numbers literal. Rigs disagree on where the thumb starts.
        for part, variants, english, digits in (
            ('腕捩', ('腕捻', '臂扭转', '臂扭轉'), ('armtwist',), ('', '1', '2', '3')),
            ('手捩', ('手捻', '手扭转', '手扭轉'), ('wristtwist',), ('', '1', '2', '3')),
            ('親指', ('拇指', '大拇指'), ('thumb',), '012'),
            ('人指', ('人差指', '人差し指', '食指'), ('index', 'indexfinger', 'handindex'), '123'),
            ('中指', (), ('middle', 'middlefinger', 'handmiddle'), '123'),
            ('薬指', ('无名指', '無名指'), ('ring', 'ringfinger', 'handring'), '123'),
            ('小指', ('小拇指',), ('little', 'pinky', 'littlefinger', 'handpinky'), '123'),
        ):
            for digit in digits:
                target = side + part + digit
                for variant in (part, *variants):
                    table[side + variant + digit] = target
                for word in english:
                    for suffix in (short, long):
                        table[suffix + word + digit] = table[word + digit + suffix] = target
                        table[word + suffix + digit] = target
    return table


_ANATOMY = _lexicon()


_SEPARATORS = re.compile(r'[:|/\\：｜／＼]')


def _split(key):
    # Never infer a role from an arbitrary suffix such as "sword_hand_R".
    path = _SEPARATORS.split(key)
    return tuple(part.strip() for part in path[:-1] if part.strip()), path[-1].strip()


def _semantic(local):
    local = re.sub(r'^bip0*1[ ._\-]+', '', local)
    local = re.sub(r'[ ._\-]', '', local)
    return _ANATOMY.get(re.sub(r'(?<!\d)0([0-3])(?!\d)', r'\1', local))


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
    candidates: tuple[int, ...] = ()


def _register(table, key, index):
    # Bound memory and reporting work even for thousands of duplicate names.
    # Two witnesses suffice to prove ambiguity. Retain a third for diagnostics.
    candidates = table.setdefault(key, [])
    if len(candidates) < 3 and index not in candidates:
        candidates.append(index)


def _display(pair):
    def compact(label):
        label = ' '.join(label.split())
        return label if len(label) <= 56 else label[:30] + '…' + label[-24:]
    return ' / '.join(dict.fromkeys(compact(label) for label in pair if label.strip()))


class NameMatcher:
    """Index both language fields once. Identical labels on one bone count once."""
    def __init__(self, pairs, width=15, aliases=None, *, anatomy=True, eligible=None):
        self.width = width
        self.aliases = _aliases(aliases)
        self.full, self.prefix, self.semantic = {}, {}, {}
        self.local, self.scoped, self.local_prefix = {}, {}, {}
        self.scopes = set()
        self.prefix_labels = {}
        self.pairs = {}
        self.anatomy = anatomy
        self.cache = {}
        for i, pair in enumerate(pairs):
            if eligible is not None and i not in eligible:
                continue
            if not isinstance(pair, (list, tuple)) or not all(isinstance(n, str) for n in pair):
                raise ValueError(f'无效的 PMX 名称数组，下标 {i}')
            self.pairs[i] = pair
            for name in pair:
                key = normalize(name)
                if not key:
                    continue
                _register(self.full, key, i)
                self._prefixes(self.prefix, name, i)
                if anatomy:
                    scope, local = _split(key)
                    role = _semantic(local)
                    if role:
                        _register(self.semantic, role, i)
                        if scope:
                            _register(self.scoped, (scope, 'role', role), i)
                    if local:
                        _register(self.local, local, i)
                        if scope:
                            self.scopes.add(scope)
                            _register(self.scoped, (scope, 'local', local), i)
                            # Slice original bytes before folding case or character width.
                            self._prefixes(self.local_prefix, _SEPARATORS.split(name)[-1].strip(), i)

    def _prefixes(self, table, name, index):
        for codec in ('cp932', 'gbk'):
            try:
                raw = name.encode(codec)
            except UnicodeEncodeError:
                continue
            if len(raw) <= self.width:
                continue
            short = raw[:self.width]
            _register(table, short, index)
            try:
                label = short.decode(codec)
            except UnicodeDecodeError:
                # Exporters can drop a split character or retain its lead byte.
                label = short[:-1].decode(codec)
                _register(table, (short[-1], normalize(label), 'split'), index)
                self.prefix_labels.setdefault(short, label)
                short = short[:-1]
                _register(table, short, index)
            self.prefix_labels.setdefault(short, label)
            _register(table, (len(short), normalize(label)), index)

    def _select(self, indices, source, priority):
        if len(indices) == 1:
            return Match(indices[0], source, priority)
        examples = '、'.join('#' + str(i) for i in indices)
        labels = '，'.join(f'#{i} {_display(self.pairs[i])}' for i in indices)
        return Match(None, source, priority, f'候选不唯一，含 {examples}（{labels}）', tuple(indices))

    def _lookup(self, table, keys, priority):
        # Both CP932 and GBK may decode cleanly. An equal-strength match to a
        # different indexed label is ambiguous, independent of codec order.
        found = {}
        for name, key in keys:
            for index in table.get(key, ()):
                found.setdefault(index, name)
        if found:
            indices = list(found)[:3]
            return self._select(indices, found[indices[0]], priority)

    def _truncated(self, table, field, complete, cut):
        if field in table:
            # A final lead byte can be significant even when undecodable.
            return self._select(table[field], self.prefix_labels[field], 2)
        keys = [(name, (len(field), normalize(name))) for name in complete]
        keys.extend((name, (field[-1], normalize(name), 'split')) for name in cut)
        return self._lookup(table, keys, 2)

    def resolve(self, field):
        field = field.split(b'\0', 1)[0]
        if field not in self.cache:
            self.cache[field] = self._resolve(field)
        return self.cache[field]

    def _resolve(self, field):
        complete, cut = spellings(field, self.width)
        manual = {}
        for name in complete + cut:
            target = self.aliases.get(normalize(name))
            if target is None:
                continue
            if re.fullmatch(r'#[0-9]{1,4}', target):
                index = int(target[1:])
                indices = [index] if index in self.pairs else []
            else:
                indices = self.full.get(target, ())
            if not indices:
                return Match(None, name, 4, '别名目标不存在')
            for index in indices:
                manual.setdefault(index, name)
        if manual:
            first = next(iter(manual))
            return self._select(list(manual)[:3], manual[first], 4)
        keys = [(name, normalize(name)) for name in complete]
        result = self._lookup(self.full, keys, 3) or self._truncated(self.prefix, field, complete, cut)
        if result:
            return result
        if self.anatomy:
            scoped, scoped_roles, locals_, roles = [], [], [], []
            for name, key in keys:
                scope, local = _split(key)
                role = _semantic(local)
                # If the named rig exists, don't borrow another rig's bones.
                if scope in self.scopes:
                    scoped.append((name, (scope, 'local', local)))
                    scoped_roles.append((name, (scope, 'role', role)))
                elif role:
                    roles.append((name, role))
                elif local:
                    locals_.append((name, local))
            result = (self._lookup(self.scoped, scoped, 1)
                      or self._lookup(self.scoped, scoped_roles, 1)
                      or self._lookup(self.local, locals_, 1)
                      or self._truncated(self.local_prefix, field, complete, cut)
                      or self._lookup(self.semantic, roles, 1))
            if result:
                return result
        display = (complete or cut)[0].strip() or '<空>'
        return Match(None, display, 0, '没有对应名称')


def right_hand(names):
    match = NameMatcher(names).semantic.get('右手首', ())
    return match[0] if len(match) == 1 else None
