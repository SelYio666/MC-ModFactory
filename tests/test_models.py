import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from core.extensions import ROOT, install, discover
from core.models import check_model, check_skill, palette, item_model
from core.neoforge import render, pretty
from core.schema import validate, read
from core.studio import Studio


class Studio16Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = ROOT/'projects'/'sunmint'
        cls.demo, cls.files, cls.plan = render(cls.source)
        cls.mob = read(ROOT/'examples/sentinel.model.json')
        cls.sword = read(ROOT/'examples/saber.model.json')

    def test_editable_models(self):
        studio = Studio(ROOT)
        for group, obj in [('mobs',self.mob), ('weapons',self.sword)]:
            self.assertEqual(studio.dispatch(dict(action='model_default',group=group)),obj)
            self.assertEqual(studio.dispatch(dict(action='model',group=group,model=obj)),obj)
            self.assertEqual(self.demo[group][0]['model'],obj)

    def test_model_mixup(self):
        for group, obj in [('mobs',self.sword), ('weapons',self.mob), ('armor',self.sword)]:
            with self.assertRaises(ValueError):
                check_model(group,obj)

    def test_bone_integrity(self):
        for i, change in [(0,dict(parent='body')), (1,dict(id='body')), (1,dict(parent='blade')),
                          (1,dict(id='bad/path')), (2,dict(pivot=[True,3,2])), (1,dict(id='constructor'))]:
            rig = deepcopy(self.mob)
            rig['bones'][i].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_model('mobs',rig)

    def test_keyframes(self):
        for name, keys in [('unknown',[[0,0,0,0]]),('head',[]),('head',[[1,0,0,0],[1,1,2,3]]),
                           ('head',[[100,0,0,0]]),('head',[[1,2,3]]),('head',[[0,0,361,0]]),
                           ('head',[[0,0,float('nan'),0]]),('head',[[2.5,0,0,0]])]:
            rig = deepcopy(self.mob)
            rig['clips']['idle']['tracks'][name] = keys
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                check_model('mobs',rig)

    def test_invalid_box(self):
        for change in [dict(size=[1,0,1]),dict(at=[-25,0,0]),dict(size=[17,1,1]),
                       dict(size=[1,-1.5,3]),dict(color='red'),dict(texture='outside')]:
            sword=deepcopy(self.sword)
            sword['boxes'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                check_model('weapons',sword)

    def test_color_limit(self):
        boxes=[dict(at=[0,0,0],size=[1,1,1],color=f'#{i:06X}') for i in range(17)]
        with self.assertRaises(ValueError):
            check_model('weapons',dict(boxes=boxes))
        check_model('weapons',dict(boxes=boxes[:16]))

    def test_skill_parameters(self):
        s=self.demo['weapons'][0]['skill']
        for change in [dict(cooldown=0),dict(cost=-1),dict(type='heal'),dict(power=True),dict(radius=15),
                       dict(angle=0),dict(type='script'),dict(fn='call')]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                check_skill(dict(s,**change))

    def test_model_payload(self):
        prefix='src/main/resources/assets/sunmint/'
        body=json.loads(self.files[prefix+'rigs/slate_guard.json'])
        self.assertEqual(body.pop('palette'),palette(self.mob))
        self.assertEqual(body,self.mob)
        item=json.loads(self.files[prefix+'models/item/dawn_sword.json'])
        self.assertEqual(item,item_model(self.sword,'sunmint:item/factory/dawn_sword'))
        self.assertTrue(all(len(x['faces'])==6 for x in item['elements']))
        self.assertIn(prefix+'textures/item/factory/dawn_sword.png',self.files)
        self.assertNotIn(prefix+'rigs/citrus_cow.json',self.files)

    def test_plugin_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            plugin=read(ROOT/'examples/foundry.json')
            self.assertEqual(install(base,json.dumps(plugin)),'foundry')
            studio=Studio(base)
            state=studio.dispatch(dict(action='create',mid='gearcraft',name='造物'))
            p=state['project']
            for row in discover(base)['list'][0]['presets']:
                p.setdefault(row['group'],[]).append(row['entry'])
            studio.dispatch(dict(action='save',mid='gearcraft',rev=state['rev'],project=p))
            _,files,_=render(base/'projects/gearcraft')
            self.assertIn('src/main/resources/assets/gearcraft/rigs/slate_guard.json',files)

    def test_legacy(self):
        p=deepcopy(self.demo)
        p.pop('characters',None)
        for group in ('mobs','weapons'):
            for x in p[group]:
                x.pop('model',None)
                x.pop('skill',None)
                x.pop('combo',None)
                x.pop('arts',None)
        validate(p,'sunmint')
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'sunmint'
            folder.mkdir()
            (folder/'project.json').write_bytes(pretty(p))
            _,files,plan=render(folder)
            self.assertFalse(any('/rigs/' in name for name in files))
            self.assertNotEqual(plan['fingerprint'],self.plan['fingerprint'])
            self.assertNotIn(b'new FactorySkill(',files['src/main/java/factory/mod_sunmint/FactoryMod.java'])
