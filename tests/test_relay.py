import base64
import json
import unittest
from copy import deepcopy

from core.extensions import ROOT
from core.interchange import convert
from core.models import check_model
from core.neoforge import render
from core.roles import check_role, source
from core.schema import read
from core.studio import Studio


class AvatarTests(unittest.TestCase):
    def setUp(self):
        self.r=read(ROOT/'examples/tide.character.json')
        self.model=self.r['model']
        self.b=self.r['battle']

    def test_legacy(self):
        self.r.pop('battle')
        self.r.pop('model')
        check_role(self.r)
        self.assertNotIn('lengths',json.loads(base64.b64decode(source(self.r))))

    def test_separate_model(self):
        data=json.loads(base64.b64decode(source(self.r)))
        self.assertNotIn('model',data)
        self.assertEqual(data['lengths'],{k:v['length'] for k,v in self.model['clips'].items()})
        self.assertEqual(len(data['lengths']),8)

    def test_default_avatar(self):
        studio=Studio(ROOT)
        self.assertEqual(self.model,studio.dispatch(dict(action='model_default',group='characters')))
        self.assertEqual(self.model,studio.dispatch(dict(action='model',group='characters',model=self.model)))
        self.assertIn('grip',[b['id'] for b in self.model['bones']])

    def test_import_sheets(self):
        doc=read(ROOT/'examples/firewing.bbmodel')
        rig=convert('characters',doc)['model']
        self.assertEqual(len(rig['sheets']),3)
        check_role(dict(self.r,model=rig))

    def test_gecko_pair(self):
        doc=read(ROOT/'examples/windbell.geo.json')
        anim=read(ROOT/'examples/windbell.animation.json')
        result=convert('characters',doc,None,anim)
        self.assertTrue(result['selection'])
        rig=convert('characters',anim,result['model'],None,{'link':result['choices'][0]})['model']
        self.assertIn('link',rig['clips'])
        self.assertEqual(rig['bones'],result['model']['bones'])

    def test_animation_only(self):
        a={'animations':{'a.qte':{'bones':{'hem':{'rotation':[5,0,0]}}},
                         'a.switch':{'bones':{'plume':{'scale':[1,1.1,1]}}}}}
        old=deepcopy(self.model)
        result=convert('characters',a,self.model)
        self.assertEqual(result['selection'],{'entry':'a.switch','link':'a.qte'})
        self.assertIn('plume',result['model']['clips']['entry']['scales'])
        self.assertEqual(self.model,old)
        self.assertEqual(old['clips']['idle'],result['model']['clips']['idle'])

    def test_avatar_bones(self):
        for patch in [{'parent':'plume'},{'pivot':[65,0,0]},{'id':'root'}]:
            d=deepcopy(self.model)
            d['bones'][1].update(patch)
            with self.assertRaises(ValueError):check_model('characters',d)

    def test_animation_validation(self):
        for patch in [{'length':401},{'scales':{'body':[[0,1,0,1]]}},
                      {'tracks':{'none':[[0,0,0,0]]}},{'positions':{'body':[[0,0,65,0]]}}]:
            m=deepcopy(self.model)
            m['clips']['entry'].update(patch)
            with self.assertRaises(ValueError):check_role(dict(self.r,model=m))
        with self.assertRaises(ValueError):check_model('mobs',self.model)

    def test_trigger_choices(self):
        for k in ('hit','perfect','kill'):
            check_role(dict(self.r,battle=dict(self.b,trigger=k)))

    def test_profile_bounds(self):
        for patch in [dict(start=121),dict(capacity=0),dict(gain=-1),dict(regen=101),dict(window=True),
                      dict(window=201),dict(trigger='fake'),dict(cooldownPct=49),dict(cooldownPct=201)]:
            with self.assertRaises(ValueError):check_role(dict(self.r,battle=dict(self.b,**patch)))

    def test_strike_bounds(self):
        for key in ('entry','link'):
            for patch in [dict(enabled=1),dict(power=0),dict(cost=121),dict(radius=13),dict(delay=-1),
                          dict(delay=41),dict(particle='none'),dict(cooldown=4),dict(name='')]:
                bad=dict(self.b,**{key:dict(self.b[key],**patch)})
                with self.assertRaises(ValueError):check_role(dict(self.r,battle=bad))

    def test_resource_paths(self):
        _,files,_=render(ROOT/'projects/sunmint')
        root='src/main/resources/assets/sunmint/'
        rig=json.loads(files[root+'rigs/players/tide.json'])
        self.assertEqual(rig['bones'],self.model['bones'])
        self.assertTrue(files[root+'textures/players/tide.png'].startswith(b'\x89PNG'))
        self.assertNotIn(root+'rigs/players/ember.json',files)
        java='src/main/java/factory/mod_sunmint/'
        self.assertIn(b'FactoryRelay.bank',files[java+'FactoryActions.java'])
        self.assertIn(b'FactoryRelay.duration',files[java+'FactoryActions.java'])
        self.assertIn(b'RenderPlayerEvent.Pre',files[java+'FactoryAvatar.java'])
        self.assertIn(b'FactoryRelay.enter',files[java+'FactoryRoles.java'])
