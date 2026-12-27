import json
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy

from core.extensions import ROOT, check_manifest
from core.interchange import convert, gecko_animations
from core.models import check_combo, check_model
from core.neoforge import render, pretty
from core.schema import read
from core.studio import Studio


class InterchangeTests(unittest.TestCase):
    def setUp(self):
        self.examples = ROOT/'examples'
        self.bb = read(self.examples/'windbell.bbmodel')
        self.geo = read(self.examples/'windbell.geo.json')
        self.anim = read(self.examples/'windbell.animation.json')
        self.combo = read(self.examples/'cascade.combo.json')

    def test_blockbench_five(self):
        result = convert('mobs', self.bb)
        self.assertEqual(result['selection'], dict(idle='hover',walk='fly',attack='attack'))
        model = result['model']
        self.assertEqual(model['bones'][1]['parent'], 'hull')
        self.assertEqual(model['clips']['idle']['positions']['hull'][1], [20,0,-2,0])
        self.assertEqual(model['clips']['attack']['scales']['hull'][1], [6,1.15,1.15,1.15])
        self.assertTrue(result['notes'])

    def test_blockbench_four(self):
        b = self.bb
        b['meta']['format_version'] = '4.10'
        for group, node in zip(b.pop('groups'), [b['outliner'][0]]+b['outliner'][0]['children'][-2:]):
            node.update({k:v for k,v in group.items() if k!='children'})
        self.assertEqual(len(convert('mobs',b)['model']['bones']),3)

    def test_geo_matches_blockbench(self):
        model = convert('mobs', self.bb)['model']
        self.geo['minecraft:geometry'][0]['bones'].reverse()
        other = convert('mobs', self.geo, None, self.anim)['model']
        self.assertEqual(other['clips'],model['clips'])
        def normalized(m):
            for b in m['bones']:
                for c in b['boxes']:c.pop('color')
            return sorted(m['bones'],key=lambda b:b['id'])
        self.assertEqual(normalized(other),normalized(model))

    def test_animation_export(self):
        rig=convert('mobs',self.bb)['model']
        self.assertEqual(gecko_animations(rig),self.anim)
        self.assertEqual(convert('mobs',self.anim,rig)['model'],rig)

    def test_animation_remap(self):
        rig=convert('mobs',self.geo)['model']
        snapshot=deepcopy(rig)
        result=convert('mobs',self.anim,rig,None,{'walk':'animation.factory.idle'})
        self.assertIn('positions',result['model']['clips']['walk'])
        self.assertEqual(rig,snapshot)
        self.assertEqual(result['model']['clips']['idle'],rig['clips']['idle'])

    def test_export_preserves_external_names(self):
        for b in self.geo['minecraft:geometry'][0]['bones']:
            if b['name']=='hull':b['name']='Main Hull'
            if b.get('parent')=='hull':b['parent']='Main Hull'
        for a in self.anim['animations'].values():
            if 'hull' in a['bones']:a['bones']['Main Hull']=a['bones'].pop('hull')
        rig=convert('mobs',self.geo)['model']
        edited=convert('mobs',self.anim,rig)['model']
        self.assertEqual(gecko_animations(edited),self.anim)

    def test_molang_rejected(self):
        self.anim['animations']['animation.factory.idle']['bones']['hull']['position']['0.0']['vector'][0]='query.life_time'
        with self.assertRaisesRegex(ValueError, 'Molang'):
            convert('mobs',self.geo,None,self.anim)

    def test_unknown_interpolation_warns(self):
        self.anim['animations']['animation.factory.idle']['bones']['hull']['position']['0.0']['easing']='easeInQuad'
        self.assertTrue(any('线性' in n for n in convert('mobs',self.geo,None,self.anim)['notes']))

    def test_geometry_errors(self):
        self.geo['minecraft:geometry'][0]['bones'][0]['parent']='wing_r'
        self.bb['elements'][0]['type']='mesh'
        for doc in (self.geo,self.bb,{'elements':[]},{'animations':{}}):
            with self.assertRaises(ValueError):convert('mobs',doc)

    def test_weapon(self):
        bb=read(self.examples/'skyblade.bbmodel')
        self.assertEqual(len(convert('weapons',bb)['model']['boxes']),8)
        bb['elements'][0]['rotation']=[10,0,0]
        with self.assertRaises(ValueError):convert('weapons',bb)

    def test_static_rotation(self):
        self.bb['elements'][0]['rotation']=[20,-10,30]
        model=convert('mobs',self.bb)['model']
        self.assertEqual(model['bones'][1]['rotation'],[-20,-10,-30])
        model['clips']['attack']['scales']['hull'][0][1]=0
        with self.assertRaises(ValueError):check_model('mobs',model)

    def test_combo_fields(self):
        check_combo(self.combo)
        for fields in (dict(window=0),dict(steps=[]),dict(steps=self.combo['steps']*3)):
            with self.assertRaises(ValueError):check_combo(dict(self.combo,**fields))
        for bad in (dict(name='%s'),dict(multiplier=True),dict(multiplier=7),dict(length=1),
                    dict(keys=[[4,0,0,1],[4,0,0,3]]),dict(keys=[[0,0,361,0]])):
            doc=deepcopy(self.combo)
            doc['steps'][0].update(bad)
            with self.assertRaises(ValueError):check_combo(doc)

    def test_plugin_and_api(self):
        check_manifest(read(self.examples/'windbell.plugin.json'))
        studio=Studio(ROOT)
        self.assertEqual(studio.dispatch(dict(action='combo')),self.combo)
        model=studio.dispatch(dict(action='convert',group='mobs',document=self.bb))['model']
        self.assertEqual(studio.dispatch(dict(action='gecko',model=model)),self.anim)

    def test_optional_client_files(self):
        p,files,_=render(ROOT/'projects/sunmint')
        mixin='src/main/resources/sunmint.factory.mixins.json'
        self.assertEqual(json.loads(files[mixin])['client'],['FactoryArmMixin'])
        self.assertTrue(any(k.endswith('FactorySwing.java') for k in files))
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'sunmint'
            folder.mkdir()
            p.pop('characters',None)
            p['mobs']=[]
            (folder/'project.json').write_bytes(pretty(p))
            files=render(folder)[1]
            self.assertTrue(any(k.endswith('FactoryMotion.java') for k in files))
            p['weapons'][0].pop('arts')
            p['weapons'][0].pop('combo')
            (folder/'project.json').write_bytes(pretty(p))
            files=render(folder)[1]
            self.assertNotIn(mixin,files)
            self.assertFalse(any(k.endswith('FactorySwing.java') for k in files))
