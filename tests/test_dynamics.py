"""Numerical and integration regressions for PMX mesh version 2."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from core import mesh
from core.mmd import configure, features, preview_data
from core.starbud import demo
from test_pmx_mesh import _sample


class DynamicMesh(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pmx, vmd = demo()
        cls.model, cls.images, notes = mesh.convert({'a.pmx':pmx, 'b.vmd':vmd}, {})
        if notes:
            raise AssertionError(notes)

    def export(self, model):
        with tempfile.TemporaryDirectory() as tmp:
            raw = mesh.pack(model,self.images)
            key = hashlib.sha256(raw).hexdigest()
            path = mesh.location(Path(tmp).resolve(),key)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(raw)
            out = mesh.resources(Path(tmp).resolve(),{'id':'tide','mesh':key},'')
            return json.loads(out['factory_mesh/tide.json'])

    def test_demo_and_data_retention(self):
        model = self.model
        self.assertEqual(model['version'],2)
        self.assertEqual(features(model),dict(sdef=288,qdef=284,physics='full',engine='bullet',terrain=True,solverIterations=14,enableExpressions=True,
                                              enableIk=True,ik=1,morphs=3,bodies=2,joints=1,soft=1))
        self.assertEqual(len(model['soft'][0]['pins']),5)
        self.assertEqual(len(next(iter(model['animations']['idle']['expressions'].values()))),9)
        self.assertEqual(len(next(iter(model['animations']['idle']['ikSwitch'].values()))),3)
        out = self.export(model)
        self.assertEqual(len(model['materialNames']),9)
        self.assertNotIn('materialNames',out)
        self.assertNotIn('names',out)
        self.assertNotIn('names',out['morphs'][0])
        self.assertEqual(out['deform'],model['deform'])
        self.assertEqual(len(out['ik'])+len(out['afterIk']),1)

    def test_duplicate_link_fails_at_import(self):
        pmx,_ = demo()
        key = struct.pack('<bifibb6f',6,8,.35,1,4,1,-.5,-.5,-1.4,.5,.5,1.4)
        invalid = struct.pack('<bifibb',6,8,.35,2,4,0)+key[13:]
        self.assertIn(key,pmx)
        with self.assertRaisesRegex(ValueError,'重复连接'):
            mesh.convert({'invalid.pmx':pmx.replace(key,invalid)},{})

    def test_switches_strip_export_only(self):
        model = copy.deepcopy(self.model)
        configure(model,dict(physics='off',enableExpressions=False,enableIk=False))
        out = self.export(model)
        for key in ('bodies','soft','joints','ik','afterIk','morphs'):
            self.assertEqual(out[key],[])
        self.assertNotIn('expressions',out['animations']['idle'])
        self.assertNotIn('ikSwitch',out['animations']['idle'])
        configure(model,dict(physics='rigid',enableExpressions=True,enableIk=True))
        out = self.export(model)
        self.assertEqual((len(out['bodies']),len(out['joints']),len(out['soft'])),(2,1,0))
        self.assertTrue(out['morphs'])
        self.assertTrue(model['soft'])

    def test_auto_cloth_pins_and_rejects_conflicts(self):
        model,_,_ = mesh.convert({'a.pmx':_sample(texture=-1)},dict(cloth=0))
        self.assertEqual(model['soft'][0]['pins'],[2])
        for q in [dict(cloth=0),dict(cloth=1),dict(cloth=-1),dict(cloth=True),dict(physics='on'),
                  dict(enableExpressions=1),dict(physics='off',cloth=0),dict(enableIk=0)]:
            with self.subTest(q=q),self.assertRaises(ValueError):
                configure(copy.deepcopy(model),q)
        model['soft'][0]['pins']=[100]
        with self.assertRaisesRegex(ValueError,'钉点'):
            configure(model,{})

    def test_expression_only_and_aliased_ik_overlay(self):
        model = copy.deepcopy(self.model)
        header = b'Vocaloid Motion Data 0002'.ljust(50,b'\0')
        data = header+struct.pack('<II15sIf4IIBI20sB',0,1,b'wink',150,.75,0,0,0,1,45,1,1,b'goal',0)
        m,_,notes = mesh.convert({'wink.vmd':data},dict(aliases={'goal':'HandIK'}),(model,self.images))
        clip = m['animations']['idle']
        self.assertIn('已保留',notes[0])
        self.assertEqual(clip['tracks'],self.model['animations']['idle']['tracks'])
        self.assertEqual(clip['duration'],5.)
        self.assertEqual(list(clip['expressions'].values()),[[[5.,.75]]])
        self.assertEqual(list(clip['ikSwitch'].values()),[[[1.5,0]]])

    def test_ik_targets_only(self):
        data = b'Vocaloid Motion Data 0002'.ljust(50,b'\0')+struct.pack('<6IIBI20sB',0,0,0,0,0,1,0,1,1,b'Head',0)
        with self.assertRaisesRegex(ValueError,'无法匹配|没有骨骼'):
            mesh.convert({'a.vmd':data},{},(copy.deepcopy(self.model),self.images))

    def test_nonlinear_controls(self):
        hdr = b'Vocaloid Motion Data 0002'.ljust(50,b'\0')
        curve = bytes(range(64))
        data = hdr+struct.pack('<I15sI3f4f64s',1,b'Head',1,0,0,0,0,0,0,1,curve)
        model,_,_ = mesh.convert({'clip.vmd':data},{},(copy.deepcopy(self.model),self.images))
        frame = next(iter(model['animations']['idle']['tracks'].values()))[0]
        self.assertEqual(frame[8:],list(range(16)))

    def test_preview_maps_only_visible_vertices(self):
        probe = {'morphs':[dict(type=1,rows=[[3,1,2,3],[9,4,5,6]]),dict(type=0,rows=[[0,.5]])]}
        self.assertEqual(preview_data(probe,{9:0}),[[1,[[0,4,5,6]]],[0,[[0,.5]]]])

    def test_old_mesh_stays_readable(self):
        old = copy.deepcopy(self.model)
        old.update(version=1,animations={})
        for key in ('deform','grants','ik','morphs','bodies','joints','soft','physics'):
            old.pop(key)
        self.assertEqual(self.export(old)['version'],1)
