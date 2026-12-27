import base64
import json
import unittest
from copy import deepcopy

from core.arts import encode
from core.extensions import ROOT, check_entry, check_manifest
from core.interchange import convert
from core.models import check_model, item_model
from core.neoforge import render
from core.schema import read
from core.studio import Studio
from core.pixels import png


class SheetTests(unittest.TestCase):
    def setUp(self):
        self.doc=read(ROOT/'examples/prismwing.bbmodel')
        self.t=self.doc['textures'][0]
        self.sheet=self.t['source'].split(',')[1]
        self.cube=self.doc['elements'][0]

    def test_preserves_bytes_both_targets(self):
        _,files,_=render(ROOT/'projects/sunmint')
        prefix='src/main/resources/assets/sunmint/'
        for path in ('entity/dusk_weaver','item/factory/dawn_greatsword'):
            self.assertEqual(files[prefix+'textures/'+path+'.png'],base64.b64decode(self.sheet))
        rig=json.loads(files[prefix+'rigs/dusk_weaver.json'])
        self.assertNotIn('sheet',rig)
        self.assertTrue(rig['textured'])
        faces=rig['bones'][0]['boxes'][0]['faces']
        item=json.loads(files[prefix+'models/item/dawn_greatsword.json'])
        for k,v in item['elements'][0]['faces'].items():
            self.assertEqual(faces[k],v['uv']+[v['rotation']])

    def test_external_png_no_path_resolution(self):
        self.t.update(source='file:///any.png',path='ignored.png')
        with self.assertRaisesRegex(ValueError,'同时选择'):
            convert('mobs',self.doc)
        output=Studio(ROOT).dispatch(dict(action='convert',group='mobs',document=self.doc,png=self.sheet))
        self.assertEqual(output['model']['sheet'],self.sheet)
        self.assertNotIn('ignored.png',json.dumps(output))

    def test_uv_resolution_differs_from_png(self):
        self.t['source']='data:image/png;base64,'+base64.b64encode(png(8,8,lambda x,y:bytes([x,y,255,255]))).decode()
        self.doc['resolution']=dict(width=8,height=8)
        m=convert('weapons',self.doc)['model']
        f=m['boxes'][0]['faces']
        self.assertEqual(f['south'],[4,0,0,8,0])
        self.assertEqual(f['west'],[4,8,8,16,90])
        self.assertEqual(f['east'][4],270)

    def test_null_and_disabled_faces(self):
        self.cube['faces']['south']['texture']=None
        self.cube['faces']['north']['enabled']=False
        self.cube['faces']['west']['texture']=self.t['uuid']
        m=convert('weapons',self.doc)['model']
        self.assertEqual(set(item_model(m,'id')['elements'][0]['faces']),{'east','west','up','down'})

    def test_invalid_uv(self):
        for patch in [dict(texture=1),dict(rotation=45),dict(uv=[-1,0,1,1]),dict(uv=[1,2,65,1]),
                      dict(uv=[1,2,3]),dict(uv=[0,1,1,False])]:
            b=deepcopy(self.doc)
            b['elements'][0]['faces']['north'].update(patch)
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                convert('mobs',b)

    def test_corrupt_sheet(self):
        bad=bytearray(base64.b64decode(self.sheet))
        bad[-7]^=1
        for body in ['#!!',base64.b64encode(bad).decode(),self.sheet[:-6]]:
            self.t['source']='data:image/png;base64,'+body
            with self.assertRaises(ValueError):
                convert('mobs',self.doc)

    def test_box_uv_and_multiple_sheets(self):
        self.cube['box_uv']=True
        with self.assertRaisesRegex(ValueError,'箱式'):
            convert('mobs',self.doc)
        self.cube['box_uv']=False
        self.doc['textures'].append(self.t)
        with self.assertRaisesRegex(ValueError,'同名'):
            convert('mobs',self.doc)

    def test_model_pairing(self):
        m=convert('weapons',self.doc)['model']
        image=m.pop('sheet')
        with self.assertRaises(ValueError):
            check_model('weapons',m)
        m['sheet']=image
        m['boxes'][0].pop('faces')
        with self.assertRaises(ValueError):
            check_model('weapons',m)

    def test_animation_only_keeps_texture(self):
        m=convert('mobs',self.doc)['model']
        result=convert('mobs',read(ROOT/'examples/windbell.animation.json'),m)
        self.assertEqual(result['model']['sheet'],self.sheet)
        self.assertEqual(result['model']['bones'],m['bones'])


class ArtsTests(unittest.TestCase):
    def setUp(self):
        self.weapon=read(ROOT/'projects/sunmint/project.json')['weapons'][0]
        self.a=self.weapon['arts']

    def test_generated_values(self):
        self.assertEqual(self.a,Studio(ROOT).dispatch(dict(action='arts_default')))
        p,files,_=render(ROOT/'projects/sunmint')
        java=files['src/main/java/factory/mod_sunmint/FactoryMod.java'].decode()
        self.assertIn('FactoryArts.read("'+encode(self.a)+'")',java)
        self.assertEqual(json.loads(base64.b64decode(encode(self.a))),self.a)
        lang=json.loads(files['src/main/resources/assets/sunmint/lang/zh_cn.json'])
        self.assertIn('坠星',lang['combo.sunmint.dawn_sword.5'])

    def test_data_plugin(self):
        plugin=check_manifest(read(ROOT/'examples/prism.plugin.json'))
        self.assertEqual(plugin['presets'][0]['entry']['arts'],{k:self.a[k] for k in plugin['presets'][0]['entry']['arts']})
        check_manifest(read(ROOT/'examples/solstice.plugin.json'))

    def test_energy_bounds(self):
        for patch in [dict(capacity=0),dict(start=101),dict(gain=-1),dict(regen=1.2),dict(cost=True)]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                check_entry('weapons',dict(self.weapon,arts=dict(self.a,**patch)))

    def test_fx_allowlist(self):
        for patch in [dict(shape='cube'),dict(particle='missing'),dict(count=49),dict(count=0),dict(script='run')]:
            with self.assertRaises(ValueError):
                check_entry('weapons',dict(self.weapon,arts=dict(self.a,fx=dict(self.a['fx'],**patch))))

    def test_branch_bounds(self):
        for patch in [dict(value=4),dict(trigger='sneak'),dict(trigger='after',value=9),dict(trigger='charged',value=101),
                      dict(name=''),dict(trigger='anything'),dict(cost=101),dict(skill={}),dict(fx={})]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                a=dict(self.a,branches=[dict(self.a['branches'][0],**patch)])
                check_entry('weapons',dict(self.weapon,arts=a))

    def test_ambiguous_branches(self):
        r=self.a['branches']
        for rules in [[r[0],r[0]],[dict(r[0],trigger='airborne',value=0),r[0]],
                      [dict(r[3],value=10),r[3]],r*2]:
            with self.assertRaises(ValueError):
                check_entry('weapons',dict(self.weapon,arts=dict(self.a,branches=rules)))

    def test_optional_air(self):
        del self.a['air']
        with self.assertRaises(ValueError):
            check_entry('weapons',self.weapon)
        self.a['branches']=[]
        check_entry('weapons',self.weapon)
        del self.weapon['combo']
        with self.assertRaises(ValueError):
            check_entry('weapons',self.weapon)

    def test_invalid_air_keys(self):
        self.a['air']['steps'][0]['keys'][1][0]=0
        with self.assertRaises(ValueError):
            check_entry('weapons',self.weapon)
