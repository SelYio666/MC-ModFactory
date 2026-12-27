"""Synthetic VMD names exercise resolution without distributing model assets."""
import struct
import unittest

from core.mmd import merge_motion
from core.mmd_match import NameMatcher, right_hand
from core.vmd_motion import read_motion
from test_matching28 import vmd


class Matching29(unittest.TestCase):
    def test_joint_numbers_sides_and_auxiliary_controls(self):
        pmx = [['左腕捩２'], ['右手捩１'], ['左人指１'], ['左薬指３'], ['右小指２'],
               ['左ひざ'], ['右肩Ｐ'], ['右足首Ｄ'], ['右手首'], ['右つま先ＩＫ']]
        labels = ['ArmTwist.L.02', 'WristTwist1_R', '左食指１'.encode('gbk'),
                  '左无名指３'.encode('gbk'), 'RightHandPinky2', '左膝盖'.encode('gbk'),
                  'ShoulderP.R', 'ankle_d_r', 'Bip001 R Hand', '右腳尖IK'.encode('gbk')]
        clip, notes = read_motion(vmd(*[(n, 1, i) for i, n in enumerate(labels)]), pmx, 1)
        self.assertEqual({k: frames[0][1] for k, frames in clip['tracks'].items()},
                         {str(i): i for i in range(len(labels))})
        self.assertIn('标准骨名', notes[0])
        matcher = NameMatcher(pmx)
        for unknown in ('ArmTwist_L', 'ArmTwist_R_02', 'Index_L_2', 'Toe_R', 'R_Ankle',
                        'sword_hand_R', 'RightShoulder', 'RightHandPinky'):
            self.assertIsNone(matcher.resolve(unknown.encode()).index, unknown)

    def test_scoped_names_do_not_steal_another_rigs_track(self):
        pmx = [['a:右手首'], ['b|Hand_R'], ['a|Tail'], ['b/Tail'], ['a:Head']]
        matcher = NameMatcher(pmx)
        self.assertEqual(matcher.resolve(b'a/Hand_R').index, 0)
        self.assertEqual(matcher.resolve(b'b:RightHand').index, 1)
        self.assertEqual(matcher.resolve(b'b\\Tail').index, 3)
        self.assertIsNone(matcher.resolve(b'b:Head').index)
        self.assertEqual(matcher.resolve(b'Tail').candidates, (2, 3))
        self.assertEqual(matcher.resolve(b'Hand_R').candidates, (0, 1))
        self.assertIsNone(right_hand(pmx))
        self.assertEqual(right_hand([['Bip01 R Hand']]), 0)
        self.assertEqual(NameMatcher([['a|Tail']]).resolve(b'Tail').index, 0)
        self.assertEqual(NameMatcher([['Tail']]).resolve(b'rig:Tail').index, 0)
        self.assertIsNone(NameMatcher([['rig:Tail']], anatomy=False).resolve(b'Tail').index)

    def test_cut_local_label_retains_the_lead_byte(self):
        base = 'ABCDEFGHIJKLMN'
        pmx = [['rig:' + base + suffix] for suffix in ('手首', '日本')]
        matcher = NameMatcher(pmx)
        self.assertEqual(matcher.resolve(base.encode()).candidates, (0, 1))
        for i, suffix in enumerate(('手', '日')):
            raw = (base.lower() + suffix).encode('cp932')[:15]
            self.assertEqual(matcher.resolve(raw).index, i)
        self.assertIsNone(matcher.resolve(base[:-1].encode()).index)
        self.assertIsNone(matcher.resolve(base.encode() + b'X').index)

    def test_distinct_decodings_need_an_explicit_choice(self):
        raw = '腰'.encode('cp932')
        other = raw.decode('gbk')
        self.assertNotEqual(other, '腰')
        pmx = [['腰'], [other]]
        self.assertEqual(NameMatcher(pmx).resolve(raw).candidates, (0, 1))
        self.assertEqual(NameMatcher(pmx, aliases={'腰': '#1'}).resolve(raw).index, 1)
        aliases = {'腰': '#1', other: '#0'}
        self.assertIsNone(NameMatcher(pmx, aliases=aliases).resolve(raw).index)
        self.assertEqual(NameMatcher([['腰', other]]).resolve(raw).index, 0)

    def test_ambiguous_same_frame_records_keep_original_labels_out_of_mesh(self):
        prefix = 'scarf_joint_001'
        pmx = [['肩飾り１', prefix + '_L'], ['肩飾り２', prefix + '_R'], ['Head', '']]
        raw = vmd((prefix, 0, 1), (prefix, 0, 2), ('Head', 0, 3), ('absent', 0, 4))
        model = dict(names=pmx, animations={}, scale=1)
        issues = []
        notes = merge_motion(model, 'run', raw, {}, diagnostics=issues)
        self.assertIn('#0、#1', notes[0])
        self.assertIn('肩飾り２', notes[0])
        self.assertIn('同帧', notes[0])
        self.assertEqual(issues[0]['source'], prefix)
        self.assertEqual(issues[0]['candidates'], [dict(index=i, names=pmx[i]) for i in (0, 1)])
        self.assertEqual(issues[1]['candidates'], [])
        self.assertEqual(list(model['animations']['run']['tracks']), ['2'])
        baseline = dict(names=pmx, animations={}, scale=1)
        self.assertEqual(merge_motion(baseline, 'run', raw, {}), notes)
        self.assertEqual(model, baseline)

    def test_ambiguous_names_bound_ui_text_but_keep_original_metadata(self):
        names = [['袖' * 4095 + str(i), 'Sleeve'] for i in range(8)]
        issues = []
        _, notes = read_motion(vmd(('Sleeve', 0, 1)), names, 1, allow_empty=True, diagnostics=issues)
        self.assertEqual(len(issues[0]['candidates']), 3)
        self.assertEqual(issues[0]['candidates'][2]['names'], names[2])
        self.assertLess(len(notes[0]), 400)

    def test_ik_switch_only_uses_qualified_controllers(self):
        model = dict(version=2, names=[['a:左足ＩＫ'], ['b:左足ＩＫ'], ['b:左足ＩＫ']],
                     scale=1, ik=[{'controller': 0}, {'controller': 2}], animations={})
        raw = vmd() + struct.pack('<5IIBI20sB', 0, 0, 0, 0, 1, 30, 1, 1, b'b|IK_Foot.L', 0)
        self.assertFalse(merge_motion(model, 'idle', raw, {}))
        self.assertEqual(model['animations']['idle']['ikSwitch'], {'2': [[1, 0]]})
