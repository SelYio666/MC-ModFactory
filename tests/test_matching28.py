"""Binary VMD/PMX compatibility tests for resolution without index guessing."""
import struct
import unittest

from core.mmd import merge_motion
from core.mmd_match import NameMatcher, right_hand
from core.mmd_sections import motion_extras
from core.pmx_mesh import _ordered_grants, read_mesh
from core.vmd_motion import read_motion
from test_pmx_mesh import _sample


def vmd(*records):
    out = b'Vocaloid Motion Data 0002'.ljust(50,b'\0') + struct.pack('<I',len(records))
    for name, frame, dx in records:
        label = name.encode('cp932') if isinstance(name,str) else name
        out += struct.pack('<15sI3f4f64s',label,frame,dx,0,0,0,0,0,1,b'')
    return out


class Matching(unittest.TestCase):
    def test_bilingual_sides_and_explicit_namespaces(self):
        pmx = [['左腕',''],['右手首',''],['右ひじ',''],['左足ＩＫ',''],['頭',''],['左人指１','']]
        keys = ['Left_Arm','Wrist.R','R_Forearm','ｌｅｇＩＫ＿Ｌ','Head','Index1.L']
        clip, notes = read_motion(vmd(*[(key,1,i) for i,key in enumerate(keys)]),pmx,1)
        self.assertEqual({k:v[0][1] for k,v in clip['tracks'].items()}, {str(i):i for i in range(6)})
        self.assertIn('标准骨名',notes[0])
        self.assertEqual(right_hand([['mixamorig:RightHand','']]),0)
        self.assertIsNone(right_hand([['sword_hand_R','']]))
        self.assertIsNone(right_hand([['手腕','Hand_R'],['右手首','']]))
        self.assertIsNone(NameMatcher([['左手首']]).resolve(b'Hand_R').index)
        self.assertIsNone(NameMatcher([['右足IK']]).resolve(b'leg_R').index)

    def test_duplicate_names_are_lazy_and_never_first_wins(self):
        names = [['LeftSleeve','sleeve'],['RightSleeve','Sleeve'],['sword','']]
        clip, notes = read_motion(vmd(('sword',1,7)),names,1)
        self.assertEqual(notes,[])
        data = vmd(('SLEEVE',1,4),('sword',2,7))
        clip, notes = read_motion(data,names,1)
        self.assertEqual(list(clip['tracks']),['2'])
        self.assertIn('#0、#1',notes[0])
        for target in ('RightSleeve','#1'):
            clip, notes = read_motion(data,names,1,{'sleeve':target})
            self.assertEqual(list(clip['tracks']),['1','2'])
            self.assertFalse(notes)
        for target in ('#3','unknown'):
            with self.assertRaisesRegex(ValueError,'别名目标'):
                read_motion(vmd(('sword',1,7)), names,1,{'sword':target})
        with self.assertRaisesRegex(ValueError,'不同'):
            read_motion(data,names,1,{'sleeve':'#1','SLEEVE':'#0'})

    def test_byte_truncation_unique_ambiguous_and_complete(self):
        name = 'scarf_joint_001'
        self.assertEqual(len(name),15)
        data = vmd((name,1,7))
        clip, notes = read_motion(data,[[name+'_L']],1)
        self.assertEqual(list(clip['tracks']),['0'])
        self.assertIn('截断名',notes[0])
        clip, _ = read_motion(data,[[name.upper()+'_L']],1)
        self.assertEqual(list(clip['tracks']),['0'])
        with self.assertRaisesRegex(ValueError,'候选不唯一'):
            read_motion(data,[[name+'_L'],[name+'_R']],1)
        clip, notes = read_motion(data,[[name+'_R'],[name]],1)
        self.assertEqual(list(clip['tracks']),['1'])
        self.assertFalse(notes)

    def test_multibyte_raw_cut_and_safe_cut(self):
        long = 'テスト用の長い骨名'
        raw = long.encode('cp932')
        for length in (14,15):
            clip, notes = read_motion(vmd((raw[:length],1,1)),[[long]],1)
            self.assertEqual(list(clip['tracks']),['0'])
            self.assertIn('截断名',notes[0])
        with self.assertRaisesRegex(ValueError,'候选不唯一'):
            read_motion(vmd((raw[:15],1,1)),[[long],[long+'左']],1)

    def test_mixed_encoding_and_strict_structure(self):
        data = vmd(('头环旋转'.encode('gbk'),0,2),('左右',1,2))
        clip, notes = read_motion(data,[['头环旋转'],['左右']],1)
        self.assertEqual(list(clip['tracks']),['0','1'])
        self.assertFalse(notes)
        for invalid in (b'x'+data[1:], data+b'\0', data+struct.pack('<I',1),vmd((b'\x81',0,1))):
            with self.assertRaises(ValueError):
                read_motion(invalid,[['头环旋转'],['左右']],1,allow_empty=True)

    def test_weak_tracks_do_not_override_or_mix_with_stronger_ones(self):
        names = [['右手首','']]
        for keys in ((('右手首',1,7),('wrist_r',2,3)), (('wrist_r',2,3),('右手首',1,7))):
            clip, notes = read_motion(vmd(*keys),names,1)
            self.assertEqual([f[1] for f in clip['tracks']['0']],[7])
            self.assertIn('多条源轨',notes[0])
            clip, _ = read_motion(vmd(*keys),names,1,{'wrist_r':'#0'})
            self.assertEqual([f[1] for f in clip['tracks']['0']],[3])
        with self.assertRaisesRegex(ValueError,'同优先级'):
            read_motion(vmd(('Hand_R',2,3),('Wrist_R',2,4)),names,1)

    def test_only_actual_ik_controls_are_candidates(self):
        model = dict(version=2,names=[['FootIK_L'],['FootIK_L']],scale=1,
                     ik=[{'controller':1}], animations={})
        data = vmd() + struct.pack('<5IIBI20sB',0,0,0,0,1,45,1,1,'左足ＩＫ'.encode('cp932'),0)
        self.assertEqual(merge_motion(model,'idle',data,{}),[])
        self.assertEqual(model['animations']['idle']['ikSwitch'],{'1':[[1.5,0]]})

    def test_ambiguous_morph_is_skipped_and_cut_bytes_supported(self):
        long = 'テスト用の長い表情'
        data = vmd() + struct.pack('<I15sIf',1,long.encode('cp932'),30,.5)
        morphs = [dict(names=[long,''])]
        out, _ = motion_extras(data,morphs,[])
        self.assertEqual(out['expressions'],{'0':[[1,.5]]})
        out, notes = motion_extras(data,morphs*2,[])
        self.assertEqual(out['expressions'],{})
        self.assertIn('唯一匹配',notes[0])


class AppendTransforms(unittest.TestCase):
    def test_child_before_parent_in_real_pmx(self):
        data = _sample(parents=(1,2,-1))
        for i, parent in [(0,1),(1,2)]:
            def row(flags):
                return struct.pack('<3fbiH3f',2,2+i,3,parent,0,flags,0,1,0)
            self.assertEqual(data.count(row(0)),1)
            data = data.replace(row(0),row(0x100)+struct.pack('<bf',parent,.5))
        model = read_mesh(data)
        self.assertEqual([g[0] for g in model['grants']],[1,0])
        self.assertEqual([b[0] for b in model['bones']],[1,2,-1])

    def test_cycle_scope_does_not_remove_other_channels_or_children(self):
        notes = []
        grants = [[0,1,1,1,1,0],[1,0,1,1,0,0],[2,1,.2,1,0,0]]
        result = _ordered_grants(grants,notes)
        self.assertEqual(result,[[2,1,.2,1,0,0],[0,1,1,0,1,0]])
        self.assertEqual(len(notes),1)
        self.assertIn('旋转',notes[0])

    def test_deep_graph_and_large_translation_gain(self):
        notes = []
        result = _ordered_grants([[i,i+1,1,0,1,0] for i in range(2047)],notes)
        self.assertEqual(len(result),2047)
        self.assertEqual(result[0][0],2046)
        self.assertFalse(notes)
        result = _ordered_grants([[i,i+1,100,0,1,0] for i in range(20)],notes)
        self.assertLess(len(result),20)
        self.assertIn('放大',notes[0])
