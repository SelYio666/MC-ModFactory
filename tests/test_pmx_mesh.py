"""Small, authored PMX meshes with no external assets."""
import json
import math
import struct
import unittest

from core.pmx_mesh import read_mesh


def _sample(*, width=1, utf16=False, extra_uv=0, kind=0,
            weights=(.25, .75, 0., 0.), bones=(0, 1, -1, -1), parents=(1, -1),
            n=3, normal=(0., 0., 2.), face=(0, 1, 2), spans=(3,), texture=0,
            y=6., offset=None, invalid=None):
    """A right triangle with two joints. The child appears before the parent."""
    stream = bytearray()
    si = {1: 'b', 2: 'h', 4: 'i'}[width]
    ui = si.upper()

    def put(fmt, *args):
        stream.extend(struct.pack('<' + fmt, *args))

    def string(s):
        raw = s.encode('utf-16-le' if utf16 else 'utf-8')
        put('i', len(raw))
        stream.extend(raw)

    def count(key, default):
        put('I', invalid if offset == key else default)

    put('4sfB8B', b'PMX ', 2.1, 8, int(not utf16), extra_uv, *([width] * 6))
    for text in ('测试', 'sample', '', ''):
        string(text)
    count('vertices', n)
    for i in range(n):
        x, vy, z = ((1., 2., 3.), (3., 2., 3.), (1., y, 5.))[i % 3]
        put('8f', x, vy, z, *normal, .5, .25)
        for _ in range(extra_uv):
            put('4f', 0, 0, 0, 0)
        put('B', kind)
        if kind == 0:
            put(si, bones[0])
        elif kind in (1, 3):
            put('2' + si + 'f', *bones[:2], weights[0])
            if kind == 3:
                put('9f', *([0.] * 9))
        else:
            put('4' + si + '4f', *bones, *weights)
        put('f', 1.)

    count('indices', len(face))
    put(str(len(face)) + ui, *face)
    count('textures', 1)
    string('衣服\\彩.png')
    count('materials', len(spans))
    for size in spans:
        string('衣服')
        string('')
        put('4f7fB5f', .5, .25, 1., .75, *([0.] * 7), 0, *([0.] * 5))
        put('2' + si + 'BBB', texture, -1, 0, 1, 0)
        string('')
        put('I', size)

    count('bones', len(parents))
    for i, parent in enumerate(parents):
        string(f'骨{i}')
        string(f'bone{i}')
        put('3f' + si + 'iH', 2, 2 + i, 3, parent, 0, 0)
        put('3f', 0, 1, 0)
    put('4I', 0, 0, 0, 0)  # morphs, display frames, rigid bodies, joints
    put('I', 0)  # optional PMX 2.1 soft bodies
    return bytes(stream)


class PmxMesh(unittest.TestCase):
    def test_coordinates_match_bones_and_winding(self):
        for width in (1, 2, 4):
            with self.subTest(width=width):
                mesh = read_mesh(_sample(width=width, utf16=width == 2), 2.)
                self.assertEqual(mesh['scale'], .5)
                self.assertEqual(mesh['indices'], [0, 2, 1])
                self.assertEqual(mesh['vertices'][0][:8], [-.5, 0., .5, 0., 0., -1., .5, .25])
                self.assertEqual(mesh['vertices'][2][:3], [-.5, 2., -.5])
                self.assertEqual(mesh['bones'], [[1, 0., 0., .5], [-1, 0., .5, .5]])
                self.assertEqual(mesh['names'], [['骨0', 'bone0'], ['骨1', 'bone1']])
                self.assertEqual(mesh['materials'], [
                    dict(count=3, rgba=[.5, .25, 1., .75], texture='衣服\\彩.png')])
                json.dumps(mesh, allow_nan=False)

    def test_sixteen_components_and_normalized_weights(self):
        for kind in range(5):
            weights = (.125, .375, 0., 0.) if kind in (2, 4) else (.25, .75, 0., 0.)
            mesh = read_mesh(_sample(kind=kind, weights=weights))
            v = mesh['vertices'][0]
            self.assertEqual(len(v), 16)
            self.assertEqual(v[8:], [0, 1., 0, 0., 0, 0., 0, 0.] if kind == 0
                             else [0, .25, 1, .75, 0, 0., 0, 0.])
            if kind in (3, 4):
                self.assertEqual(mesh['deform']['0'][0], kind)
                self.assertEqual(len(mesh['deform']['0']), 10 if kind==3 else 1)

    def test_material_ranges_unsigned_indices_and_untextured_fallback(self):
        sample = _sample(n=132, face=(0, 1, 2, 0, 1, 131), spans=(3, 3), texture=-1, extra_uv=4)
        mesh = read_mesh(sample)
        self.assertEqual(mesh['indices'], [0, 2, 1, 0, 131, 1])
        self.assertEqual([m['texture'] for m in mesh['materials']], ['', ''])
        self.assertEqual([m['count'] for m in mesh['materials']], [3, 3])
        self.assertIn('UV', ' '.join(mesh['warnings']))

    def test_missing_normals_use_reflected_geometry(self):
        mesh = read_mesh(_sample(normal=(0., 0., 0.), n=4))
        self.assertAlmostEqual(mesh['vertices'][0][4], -1 / math.sqrt(5))
        self.assertAlmostEqual(mesh['vertices'][0][5], -2 / math.sqrt(5))
        self.assertEqual(mesh['vertices'][3][3:6], [0., 1., 0.])
        self.assertIn('法线', ' '.join(mesh['warnings']))

    def test_long_parent_chain_is_iterative(self):
        parents = tuple(range(1, 2048)) + (-1,)
        self.assertEqual(len(read_mesh(_sample(width=2, parents=parents))['bones']), 2048)

    def test_bad_model_rejected(self):
        for params in (dict(parents=(1, 0)), dict(parents=(2, -1)), dict(parents=(0, -1)),
                       dict(kind=0, bones=(-1,)), dict(kind=1, bones=(0, 2)),
                       dict(kind=1, weights=(1.2,)), dict(kind=1, weights=(math.nan,)),
                       dict(kind=2, weights=(0., 0., 0., 0.)),
                       dict(kind=4, weights=(.5, .2, .3, 0.)), dict(kind=5),
                       dict(normal=(0, math.inf, 0)), dict(y=math.nan), dict(y=2.),
                       dict(face=(0, 1, 4)), dict(face=(0, 1)), dict(spans=(1, 2)),
                       dict(spans=(6,)), dict(texture=1), dict(texture=-2), dict(extra_uv=5)):
            with self.subTest(params=params), self.assertRaises(ValueError):
                read_mesh(_sample(**params))

    def test_bounds_and_truncation(self):
        for key, value in {'vertices': 120001, 'indices': 540003, 'materials': 257,
                           'bones': 2049, 'textures': 4097}.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                read_mesh(_sample(offset=key, invalid=value))
        sample = _sample()
        for data in (b'', b'FAKE' + sample[4:], sample[:100], sample[:-5]):
            with self.assertRaises(ValueError):
                read_mesh(data)
        for height in (0, True, None, 1e300, math.nan):
            with self.assertRaises(ValueError):
                read_mesh(sample, height)
