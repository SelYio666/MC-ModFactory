"""Exercise real binary conversion, the workbench, and generated game resources."""
import base64
import io
import json
import math
import shutil
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from core import mesh
from core.build import inspect_assets, ROOT
from core.neoforge import render
from core.pixels import png
from core.starbud import demo
from core.studio import Studio, digest
from core.texture_resolver import pick_texture
from core.vmd_motion import read_motion
from test_pmx_mesh import _sample


def motion(*rows):
    header = b'Vocaloid Motion Data 0002'.ljust(50,b'\0')
    return header + struct.pack('<I',len(rows)) + b''.join(
        struct.pack('<15sI3f4f64s',name.encode('cp932'),time,*v,*q,b'')
        for name,time,v,q in rows)


def archive(**entries):
    data = io.BytesIO()
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in entries.items():
            z.writestr(k,v)
    return data.getvalue()


class Motion(unittest.TestCase):
    def test_retarget_axes_rotation_order_and_duplicate(self):
        def key(t,x):
            return ('頭',t,[x,2,-6],[2,-2,2,2])
        raw = motion(key(30,4),key(0,0),key(30,8),('手',10,[0]*3,[0,0,0,1]))
        clip,notes = read_motion(raw,[['骨','Head']],.5,{'頭':'ＨＥＡＤ'})
        self.assertEqual(clip['duration'],1.)
        self.assertEqual(clip['tracks']['0'][1],[1,4,1,3,-.5,.5,.5,.5])
        self.assertEqual(clip['tracks']['0'][0][0],0)
        self.assertEqual(len(notes),2)

    def test_bad_motion(self):
        good = ('骨',0,[0]*3,[0,0,0,1])
        cases = [b'',motion(),motion(good)[:-1],motion(('notfound',*good[1:])),
                 motion(('骨',0,[0]*3,[0]*4)),motion(('骨',18001,*good[2:])),
                 motion(('骨',0,[math.inf,0,0],good[3])),motion(('骨',0,[0]*3,[math.nan]*4))]
        for data in cases:
            with self.subTest(n=len(data)), self.assertRaises(ValueError):
                read_motion(data,[['骨','bone']],1)

    def test_static_does_not_require_motion(self):
        model,_=demo()
        files={'a.pmx':model,'b.vmd':motion()}
        with self.assertRaisesRegex(ValueError,'没有骨骼'):
            mesh.convert(files,{})
        m,_,_=mesh.convert(files,dict(static=True))
        self.assertFalse(m['animations'])

    def test_multiple_selection(self):
        data=_sample(texture=-1)
        with self.assertRaisesRegex(ValueError,'明确选择'):
            mesh.convert({'a.pmx':data,'b.pmx':data},{})
        self.assertEqual(mesh.convert({'a.pmx':data,'b.pmx':data},{'model':'a.pmx'})[0]['indices'],[0,2,1])


class Materials(unittest.TestCase):
    def test_paths(self):
        paths=['a/é.png','b/X.png','c/x.png']
        self.assertEqual(pick_texture('..\\a\\E\u0301.png','z/a.pmx',paths),paths[0])
        self.assertEqual(pick_texture('X.png','b/b.pmx',paths),paths[1])
        for path in ('x.png','../../a','/x.png','C:foo','\\\\box\\x','bad\x00name'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                pick_texture(path,'a/b.pmx',paths)

    def test_textured_zip(self):
        image=png(600,2,lambda x,y:b'\x33\x66\xcc\xff')
        data=archive(**{'a/m.pmx':_sample(),'a/衣服/彩.PNG':image})
        m,images,notes=mesh.convert(mesh.collect([('a.zip',data)]),{})
        self.assertEqual(images[m['materials'][0]['texture']],image)
        self.assertFalse(notes)
        self.assertEqual(mesh.pack(m,images),mesh.pack(m,images))

    def test_escaping_and_duplicate_zip(self):
        for entries in [[('x.zip',archive(**{'../x.pmx':b'abc'}))],
                        [('x.pmx',b'a'),('b.zip',archive(**{'x.pmx':b'b'}))]]:
            with self.assertRaises(ValueError):
                mesh.collect(entries)

    def test_missing_or_invalid_textures(self):
        files={'m.pmx':_sample()}
        with self.assertRaisesRegex(ValueError,'未找到'):
            mesh.convert(files,{})
        self.assertIn('改用材质色',mesh.convert(files,dict(fallback=True))[2][0])
        with self.assertRaises(ValueError):
            mesh.convert(dict(files,**{'彩.png':b'garbage'}),dict(fallback=True))


class Binding(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # Use the same canonical temp root as Studio, even when Windows gives TMP a short name.
        self.root=Path(temp.name).resolve()
        self.folder=self.root/'projects/sunmint'
        self.folder.mkdir(parents=True)
        shutil.copyfile(ROOT/'projects/sunmint/project.json',self.folder/'project.json')
        self.app=Studio(self.root)

    def call(self,action,**kwargs):
        args=dict(action='mesh_'+action,mid='sunmint',role='tide',rev=digest(self.folder))
        return self.app.dispatch({**args,**kwargs})

    def bind(self):
        token=self.call('preview',demo=True,no_view=True)['token']
        doc=self.call('apply',token=token)
        return doc['project']['characters'][0]['mesh']

    def test_preview_guard(self):
        before=digest(self.folder)
        job=self.call('preview',demo=True)
        self.assertEqual(job['report']['animations']['idle']['tracks'],12)
        self.assertTrue(job['report']['view']['faces'])
        surface=job['report']['surfaces'][8]
        self.assertTrue(surface['label'] and surface['soft'] and surface['faces']>0)
        self.assertFalse((self.folder/'meshes').exists())
        for args in [dict(role='ember'),dict(rev='old'),dict(token='bad')]:
            with self.assertRaises(ValueError):
                self.call('apply',**{'token':job['token'],**args})
        self.assertEqual(before,digest(self.folder))

    def test_preview_channels_follow_draw_indices(self):
        from core.starbud import demo_files
        files = demo_files()
        model, images, _ = mesh.convert(files,{})
        view = self.call('preview',demo=True)['report']['view']
        self.assertEqual(view['ik'], model['ik'])
        self.assertEqual(len(view['uv']),len(view['points']))
        self.assertEqual(len(view['deform']),len(model['deform']))
        key = view['materials'][8][4]
        self.assertEqual(base64.b64decode(view['textures'][key]), files['solar.png'])
        self.assertEqual(set(view['textures']), {key})
        for i, (a,b,c,k) in enumerate(view['faces']):
            self.assertEqual(view['materials'][k][4],model['materials'][k]['texture'])
            for pos,j in enumerate((a,b,c)):
                original = model['indices'][3*i+pos]
                v = model['vertices'][original]
                self.assertEqual(view['points'][j],v[:3]+v[8:])
                self.assertEqual(view['uv'][j],v[6:8])
                self.assertEqual(view['deform'].get(j),model['deform'].get(str(original)))
        self.bind()
        current=self.call('current')['report']['view']
        self.assertEqual(current['textures'],view['textures'])
        self.assertEqual(current['deform'],view['deform'])
        off=self.call('preview',settings_only=True,enableIk=False,terrain=False)['report']['view']
        self.assertEqual(off['ik'],[])
        self.assertEqual(off['simulation']['terrains'],{'none':[]})

    def test_settings_only_preserves_actions(self):
        with self.assertRaises(ValueError):
            self.call('preview',settings_only=True)
        self.bind()
        old=self.call('current')['report']
        job=self.call('preview',settings_only=True,physics='rigid',enableIk=False)
        self.assertFalse(job['report']['model_replaced'])
        self.assertEqual(self.call('current')['report'],old)
        self.call('apply',token=job['token'])
        new=self.call('current')['report']
        self.assertFalse(new['features']['enableIk'])
        self.assertEqual(new['features']['physics'],'rigid')
        self.assertEqual(new['animations'],old['animations'])
        with self.assertRaises(ValueError):
            self.call('preview',demo=True,settings_only=True)

    def test_parallel_preview_and_stale_guard(self):
        a=self.call('preview',demo=True,no_view=True)
        b=self.call('preview',demo=True,role='ember',no_view=True)
        self.call('apply',token=a['token'])
        with self.assertRaises(ValueError):
            self.call('apply',role='ember',token=b['token'])

    def test_missing_sidecar_cannot_be_saved(self):
        doc=json.loads((self.folder/'project.json').read_text('utf8'))
        doc['characters'][0]['mesh']='0'*64
        with self.assertRaisesRegex(ValueError,'缺少角色绑定'):
            self.app.write(self.folder,doc,None,None)

    def test_export_and_tamper(self):
        key=self.bind()
        _,files,_=render(self.folder)
        base='src/main/resources/assets/sunmint/'
        obj=json.loads(files[base+'factory_mesh/tide.json'])
        self.assertGreater(len(obj['indices']),4368)
        self.assertEqual(len(obj['animations']['idle']['tracks']),12)
        for m in obj['materials']:
            self.assertTrue(files[base+m['texture']].startswith(mesh.SIGNATURE))
        self.assertTrue(any(k.endswith('FactoryMesh.java') for k in files))
        self.assertFalse(any(k.endswith(('.pmx','.vmd')) for k in files))
        mesh.location(self.folder,key).write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'发生变化'):
            render(self.folder)

    def test_replace_motion_and_restore_model(self):
        first=self.bind()
        before=self.call('current',no_view=True)['report']
        a,b=demo()
        file={'name':'a.zip','data':base64.b64encode(archive(**{'a.pmx':a,'run.vmd':b})).decode()}
        job=self.call('preview',files=[file],motion_only=True,clip='walk',no_view=True)
        self.assertFalse(job['report']['model_replaced'])
        self.assertEqual(set(job['report']['animations']),{'walk','idle'})
        self.call('apply',token=job['token'])
        self.assertEqual(len(self.call('current',no_view=True)['report']['animations']),2)
        doc=self.call('remove')
        self.assertNotIn('mesh',doc['project']['characters'][0])
        old=next(f for f in (self.folder/'history').iterdir() if first in (f/'project.json').read_text('utf8'))
        self.app.dispatch(dict(action='restore',mid='sunmint',rev=doc['rev'],key=old.name))
        self.assertEqual(self.call('current',no_view=True)['report'],before)

    def test_manifest_covers_mesh(self):
        key=self.bind()
        name='meshes/'+key+'.zip'
        manifest=self.folder/'assets_manifest.json'
        asset=dict(path=name,origin='sample',private=False,license='original',sha256=key)
        manifest.write_text(json.dumps(dict(allowed_licenses=['original'],assets=[asset])),encoding='utf8')
        self.assertEqual(inspect_assets(self.folder)[0]['converted_meshes'],1)
        asset['path']='other.zip'
        shutil.copyfile(self.folder/name,self.folder/'other.zip')
        manifest.write_text(json.dumps(dict(allowed_licenses=['original'],assets=[asset])),encoding='utf8')
        with self.assertRaisesRegex(ValueError,'缺少转换模型'):
            inspect_assets(self.folder)
