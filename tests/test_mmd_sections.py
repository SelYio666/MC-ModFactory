"""Authored PMX 2.0 / 2.1 tails and VMD clips. No third-party models."""
import math
import struct
import unittest

from core.mmd_sections import motion_extras, sections
from toolchain.tools.pmx_reader import _Reader


def pack(fmt, *values):
    return struct.pack('<'+fmt, *values)


def table(*items):
    return pack('I',len(items)) + b''.join(items)


def name(s):
    raw = s.encode()
    return pack('i',len(raw)) + raw


def morph(kind, row):
    return name('笑') + name('smile') + pack('BB', 3, kind) + table(row)


def body(mode=2, group=3, bone=-1):
    return bytes(8) + pack('bBHB14fB', bone, group, 65534, 2, 1,2,3, 3,4,5, 1,2,3, 2,.1,.2,.3,.4, mode)


def joint(kind=0, a=0, b=-1):
    return bytes(8) + pack('Bbb24f', kind,a,b, 3,4,5, 1,2,3, -2,-4,-6, 8,10,12,
                           -1,-2,-3, 4,5,6, 3,2,1, 4,5,6)


def soft(near=1, pin=129, shape=0):
    return (bytes(8) + pack('BbBHBii2fi', shape,0,15,65534,7,2,4,3,.5,4)
            + pack('18f4i3f', *range(18), 1,2,3,4, .25,.5,1)
            + table(pack('bBB', 0,128,near)) + table(pack('B', pin)))


def tail(morphs=(), bodies=(), joints=(), cloth=(), version=2.1):
    return (table(*morphs) + table() + table(*bodies) + table(*joints)
            + (table(*cloth) if version > 2 else b''))


def parse(raw, version=2.1):
    return sections(_Reader(raw,'fixture'),bytes([1,4,1,1,1,1,1,1]),
                    version, .5, [1,2,3], 130, 2, 2)


class PmxSections(unittest.TestCase):
    def test_every_morph_kind(self):
        m = [morph(0, pack('bf', 1,.5)),
             morph(1, pack('B3f', 128,1,2,-4)),
             morph(2, pack('b7f', 1,-2,4,8, 1,-1,1,1)),
             *(morph(k, pack('B4f',129,.5,.25,1,2)) for k in range(3,8)),
             morph(8, pack('bB28f', -1,1,*range(28))),
             morph(9, pack('bf', 8,.75)),
             morph(10,pack('bB6f', 0,1, 2,4,6, 7,8,9))]
        info = parse(tail(m, [body()]))
        rows = [morph['rows'][0] for morph in info['morphs']]
        self.assertEqual([x['type'] for x in info['morphs']],list(range(11)))
        self.assertEqual(info['morphs'][2]['names'], ['笑','smile'])
        self.assertEqual(rows[0],[1,.5])
        self.assertEqual(rows[1],[128,.5,1,2])
        self.assertEqual(rows[2],[1,-1,2,-4,-.5,.5,.5,.5])
        for k in range(3,8):
            self.assertEqual(rows[k],[129,.5,.25,1,2])
        self.assertEqual(rows[8],[-1,1,*range(28)])
        self.assertEqual(rows[9],[8,.75])
        self.assertEqual(rows[10],[0,1,1,2,-3,-7,-8,9])

    def test_mixed_widths_and_utf16(self):
        # Vertex references are unsigned, while material -1 means "all".
        def record(kind, data):
            return pack('i',2) + '顔'.encode('utf-16-le') + pack('iBB',0,2,kind) + table(data)
        morphs = [record(0,pack('if',1,.5)),record(1,pack('H3f',55000,0,2,0)),
                  record(8,pack('hB28f',-1,0,*range(28)))]
        raw = tail(morphs)
        info = sections(_Reader(raw,'fixture'),bytes([0,0,2,1,2,1,4,1]),
                        2.1,.5,[0,0,0],55001,1,1)
        group,vertex,material = info['morphs']
        self.assertEqual(group['rows'][0],[1,.5])
        self.assertEqual(vertex['names'],['顔',''])
        self.assertEqual(vertex['rows'][0],[55000,0,1,0])
        self.assertEqual(material['rows'][0][0],-1)

    def test_body_and_joint_limits(self):
        raw = tail(bodies=[body(k) for k in range(3)],joints=[joint(i) for i in range(6)])
        info = parse(raw)
        self.assertEqual([b['mode'] for b in info['bodies']],[0,1,2])
        b = info['bodies'][0]
        self.assertEqual((b['group'],b['mask'],b['shape']),(3,65534,2))
        self.assertEqual(b['size'],[.5,1,1.5])
        self.assertEqual(b['pos'],[1,1,-1])
        self.assertEqual(b['rot'],[-1,-2,3])
        for i,j in enumerate(info['joints']):
            self.assertEqual((j['type'],j['a'],j['b']),(i,0,-1))
            if i==3:
                self.assertEqual(j['min'],[-2,-4,-6])
                self.assertEqual(j['max'],[8,10,12])
                self.assertEqual(j['rmin'],[-1,-2,-3])
                self.assertEqual(j['twist'],[-4,-5,6])
                continue
            self.assertEqual(j['min'],[-1,-2,-6])
            self.assertEqual(j['max'],[4,5,3])
            self.assertEqual(j['rmin'],[-1 if i==5 else -4,-5,-3])
            self.assertEqual(j['rmax'],[4 if i==5 else 1,2,6])
            self.assertEqual(j['spring'],[3,1 if i==4 else 2,1])
            self.assertEqual(j['twist'],[4,-5 if i==4 else 5,6])

    def test_soft_and_legacy(self):
        self.assertEqual(parse(tail(version=2),2.)['soft'],[])
        for k in (0,1):
            info = parse(tail(bodies=[body()],cloth=[soft(shape=k)]))
            s, = info['soft']
            self.assertEqual((s['shape'],s['margin'],s['material']),(k,.25,0))
            self.assertEqual(s['anchors'],[[0,128,1]])
            self.assertEqual(s['pins'],[129])
            self.assertEqual(s['config'],list(range(12)))
            self.assertEqual(s['cluster'],list(range(12,18)))
            self.assertEqual(s['iterations'],[1,2,3,4])
            self.assertEqual(s['stiffness'],[.25,.5,1])

    def test_invalid_references_and_payloads(self):
        bad = [tail([morph(0,pack('bf',0,.5))]),tail([morph(1,pack('B3f',130,1,2,3))]),
               tail([morph(3,pack('B4f',0,1,2,3,math.inf))]),tail([morph(2,bytes(29))]),
               tail([morph(10,bytes(26))]),tail(bodies=[body(bone=2)]),
               tail(bodies=[body(mode=3)]),tail(bodies=[body(group=16)]),
               tail(bodies=[body()],joints=[joint(b=1)]),tail(cloth=[soft()]),
               tail(bodies=[body()],cloth=[soft(pin=130)]),
               tail(bodies=[body()],cloth=[soft(near=2)]),
               pack('III',0,0,513), pack('4I',0,0,0,1025), pack('5I',0,0,0,0,65)]
        for i,b in enumerate(bad):
            with self.subTest(case=i), self.assertRaises(ValueError):
                parse(b)

    def test_all_truncations(self):
        data = tail(bodies=[body()],joints=[joint()],cloth=[soft()])
        for i in range(len(data)):
            with self.subTest(offset=i), self.assertRaises(ValueError):
                parse(data[:i])


HEADER = b'Vocaloid Motion Data 0002'.ljust(50,b'\0')
MORPHS = [dict(names=['笑','smile']),dict(names=['笑','Smile2']),dict(names=['头环旋转',''])]
BONES = [['手','arm']]


def vmd(expressions=(),switches=()):
    return (HEADER + table(bytes(111))
            + table(*(pack('15sIf', name, frame, weight) for name,frame,weight in expressions))
            + table(bytes(61)) + table(bytes(28)) + table(bytes(9))
            + table(*(pack('IBI20sB', frame,1,1,name,enabled) for name,frame,enabled in switches)))


class MotionSections(unittest.TestCase):
    def test_mixed_names_duplicate_order_and_ik(self):
        data = vmd([('笑'.encode('cp932'),30,.25),(b'SMILE',0,0),(b'smile',30,.75),
                    ('头环旋转'.encode('gbk'),60,1),(b'unmatched',45,1)],
                   [(b'arm',15,1),('手'.encode('cp932'),0,0),(b'arm',15,0),(b'jaw',3,0)])
        out, notes = motion_extras(data,MORPHS,BONES)
        self.assertEqual(out['expressions'],{'0':[[0,0],[1,.75]],'2':[[2,1]]})
        self.assertEqual(out['ikSwitch'],{'0':[[0,0],[.5,0]]})
        self.assertEqual(len(notes),2)

    def test_expression_only_and_truncated_name(self):
        data = HEADER + table() + table(pack('15sIf',b'bright_expression',3,.25))
        out, notes = motion_extras(data,[dict(names=['bright_expression',''])],[])
        self.assertEqual(out,dict(expressions={'0':[[.1,.25]]},ikSwitch={}))
        self.assertFalse(notes)

    def test_invalid_fields(self):
        for b in (HEADER[:-1], HEADER+pack('II',0,60001), vmd()[:-2],
                  vmd([(b'smile',0,math.nan)]), vmd([(b'smile',18001,1)]),
                  vmd(switches=[(b'arm',90,3)]), vmd(switches=[(b'arm',0,1)])[:-1]):
            with self.subTest(size=len(b)), self.assertRaises(ValueError):
                motion_extras(b,MORPHS,BONES)
