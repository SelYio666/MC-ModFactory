import base64
import json
import struct
import unittest
import zlib
from copy import deepcopy
from core.extensions import ROOT, check_entry, check_manifest
from core.interchange import convert
from core.models import check_model
from core.neoforge import material, render
from core.schema import read
from core.sheets import packed, unfilter
from core.textures import SIGNATURE, chunk


class MultipleSheets(unittest.TestCase):
    def setUp(self):
        self.doc=read(ROOT/'examples/firewing.bbmodel')
        self.layers=self.doc['textures']
        self.first=self.doc['elements'][0]['faces']

    def test_mixed_external_order(self):
        expected=convert('mobs',self.doc)['model']
        images={t['name'].upper():t.pop('source').split(',')[1] for t in self.layers[:0:-1]}
        result=convert('mobs',self.doc,None,None,None,images)
        self.assertEqual(result['model'],expected)
        self.assertEqual(len(result['notes']),3)

    def test_uuid_id_and_index(self):
        self.layers[1]['id']='gold'
        self.first['west']['texture']='#gold'
        self.first['up']['texture']=self.layers[2]['uuid']
        box=convert('weapons',self.doc)['model']['boxes'][0]
        self.assertEqual(box['faces']['north'][5],0)
        self.assertEqual(box['faces']['west'][5],1)
        self.assertEqual(box['faces']['up'][5],2)

    def test_invalid_references(self):
        for bad in [True,5,'#unknown',{},-1]:
            self.first['east']['texture']=bad
            with self.assertRaises(ValueError):
                convert('mobs',self.doc)

    def test_missing_and_extra_files(self):
        self.layers[1]['source']='file:///not-read.png'
        with self.assertRaisesRegex(ValueError,'sun.png'):
            convert('mobs',self.doc)
        with self.assertRaisesRegex(ValueError,'未匹配'):
            convert('mobs',self.doc,None,None,None,{'sun.png':self.layers[0]['source'].split(',')[1],'wrong.png':''})

    def test_bound(self):
        self.layers.extend(dict(self.layers[2],name=f't{i}.png',id=str(i+3),uuid=str(i+100)) for i in range(5))
        model=convert('mobs',self.doc)['model']
        self.assertEqual(len(packed(model)[2]),8)
        self.layers.append(self.layers[-1])
        with self.assertRaisesRegex(ValueError,'8'):
            convert('mobs',self.doc)

    def test_sheet_validation(self):
        model=convert('weapons',self.doc)['model']
        for k in [-1,3,False,'1']:
            model['boxes'][0]['faces']['up'][5]=k
            with self.assertRaises(ValueError):
                check_model('weapons',model)
        model['boxes'][0]['faces']['up'][5]=1
        model['sheets'][0]['name']='../outside.png'
        with self.assertRaises(ValueError):
            check_model('weapons',model)

    def test_each_texture_survives_atlas(self):
        model=convert('mobs',self.doc)['model']
        original=deepcopy(model)
        mapped,image,raws=packed(model)
        self.assertEqual(model,original)
        w,h=struct.unpack('>II',image[16:24])
        rows=list(unfilter(image))
        for side in ('north','west','up'):
            source=model['bones'][0]['boxes'][0]['faces'][side]
            uv=mapped['bones'][0]['boxes'][0]['faces'][side]
            self.assertEqual(len(uv),5)
            self.assertEqual(uv[4],source[4])
            i=source[5]
            sw,sh=struct.unpack('>II',raws[i][16:24])
            x=round((w*uv[0]-source[0]*sw)/16)
            y=round((h*uv[1]-source[1]*sh)/16)
            self.assertEqual(round(uv[2]*w/16),round(x+sw*source[2]/16))
            for j,row in enumerate(unfilter(raws[i])):
                self.assertEqual(rows[y+j][x*4:(x+sw)*4],row)
                self.assertEqual(rows[y+j][x*4-4:x*4],row[:4])
            self.assertEqual(rows[y-1][x*4:(x+sw)*4],rows[y][x*4:(x+sw)*4])

    def test_all_predictors_rgb_and_rgba(self):
        for c in (3,4):
            rows=[bytes((17*y+13*x)%256 for x in range(5*c)) for y in range(5)]
            stream=bytearray()
            for y,row in enumerate(rows):
                stream.append(y)
                for x,val in enumerate(row):
                    a=row[x-c] if x>=c else 0
                    b=rows[y-1][x] if y else 0
                    corner=rows[y-1][x-c] if y and x>=c else 0
                    p=a+b-corner
                    paeth=min([a,b,corner],key=lambda v:abs(v-p))
                    stream.append((val-[0,a,b,(a+b)//2,paeth][y])%256)
            raw=SIGNATURE+chunk(b'IHDR',struct.pack('>IIBBBBB',5,5,8,2 if c==3 else 6,0,0,0))
            raw+=chunk(b'IDAT',zlib.compress(stream))+chunk(b'IEND',b'')
            expected=[b''.join(r[k:k+3]+b'\xff' for k in range(0,15,3)) for r in rows] if c==3 else rows
            self.assertEqual(list(unfilter(raw)),expected)

    def test_mob_payload(self):
        model=convert('mobs',self.doc)['model']
        payload={}
        out,image=material(model,64,payload,'assets/demo/','mobs','wing')
        self.assertTrue(out['textured'])
        self.assertNotIn('sheets',out)
        self.assertEqual(len(payload),4)
        self.assertTrue(image.startswith(SIGNATURE))

    def test_item_payload(self):
        _,files,_=render(ROOT/'projects/sunmint')
        root='src/main/resources/assets/sunmint/'
        path=root+'factory_sheets/weapons/dawn_axe/'
        doc=read(ROOT/'examples/solstice.bbmodel')
        self.assertEqual(json.loads(files[path+'index.json']),[t['name'] for t in doc['textures']])
        for i,t in enumerate(doc['textures']):
            self.assertEqual(files[path+str(i)+'.png'],base64.b64decode(t['source'].split(',')[1]))
        faces=json.loads(files[root+'models/item/dawn_axe.json'])['elements'][0]['faces']
        self.assertTrue(all(len(v['uv'])==4 for v in faces.values()))


class ActionConfig(unittest.TestCase):
    def setUp(self):
        self.weapon=read(ROOT/'projects/sunmint/project.json')['weapons'][0]
        self.a=self.weapon['arts']

    def bad(self,key,patches):
        for patch in patches:
            a=dict(self.a)
            a[key]=dict(a[key],**patch)
            with self.subTest(key=key,patch=patch),self.assertRaises(ValueError):
                check_entry('weapons',dict(self.weapon,arts=a))

    def test_disabled_and_old(self):
        for key in ('dodge','charge','ultimate','persist'):
            del self.a[key]
            check_entry('weapons',self.weapon)
        check_manifest(read(ROOT/'examples/prism.plugin.json'))

    def test_persistence(self):
        for value in (True,False):
            self.a['persist']=value
            check_entry('weapons',self.weapon)
        for bad in ('false',0,1,None):
            self.a['persist']=bad
            with self.assertRaises(ValueError):
                check_entry('weapons',self.weapon)

    def test_evade(self):
        self.bad('dodge',[dict(frames=0),dict(perfect=8),dict(refund=101),dict(cooldown=7),
                          dict(speed=2),dict(name=''),dict(fx={}),dict(execute='run')])

    def test_hold(self):
        self.bad('charge',[dict(min=0),dict(min=30),dict(full=101),dict(boost=.9),dict(boost=6),
                           dict(skill=dict(type='heal',power=4,cost=0,cooldown=5))])

    def test_ultimate(self):
        self.bad('ultimate',[dict(recovery=35),dict(buff='fly'),dict(duration=0),dict(cost=101),dict(skill={})])

    def test_template_wiring(self):
        _,files,_=render(ROOT/'projects/sunmint')
        prefix='src/main/java/factory/mod_sunmint/'
        self.assertIn(b'FactoryActions::register',files[prefix+'FactoryMod.java'])
        self.assertIn(b'Player.PERSISTED_NBT_TAG',files[prefix+'FactoryActions.java'])
        for lang in ('zh_cn','en_us'):
            labels=json.loads(files['src/main/resources/assets/sunmint/lang/'+lang+'.json'])
            for code,key in zip(('dodge','charge','ultimate'),'VCG'):
                self.assertTrue(labels['key.sunmint.'+code])
                self.assertIn(('GLFW_KEY_'+key).encode(),files[prefix+'FactoryKeys.java'])
