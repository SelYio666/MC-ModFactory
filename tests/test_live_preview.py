import platform
import sys
import unittest

from core import mesh
from core.live_preview import PreviewPool, topology, ROOT
from core.native_lib import checked_binary
from core.starbud import demo
from core.texture_resolver import resolve_texture
from test_pmx_mesh import _sample


class TextureRepair(unittest.TestCase):
    def test_conservative_order(self):
        names = ['a/Ａ.png','b/a_albedo.png','c/a_N.png']
        self.assertEqual(resolve_texture('Ａ.png','a/model.pmx',names),('a/Ａ.png',''))
        self.assertEqual(resolve_texture('a.jpg','x.pmx',names)[0],names[0])
        self.assertEqual(resolve_texture('a.jpg','x.pmx',names,False)[0],None)
        self.assertEqual(resolve_texture('a.jpg','x.pmx',names[1:])[0],names[1])
        self.assertEqual(resolve_texture('a.jpg','x.pmx',names[2:])[0],None)
        self.assertEqual(resolve_texture('hair.X.png','x.pmx',['hair.png'])[0],None)

    def test_unicode_codepages_suffix(self):
        for code,name in [('cp932','まぶた'),('gbk','衣服')]:
            broken = name.encode(code).decode('cp437')+'.bmp'
            path,reason = resolve_texture(name+'.png','x.pmx',[broken])
            self.assertEqual(path,broken)
            self.assertIn(code.upper(),reason)
        self.assertEqual(resolve_texture('left coat.png','x.pmx',['left_coat_basecolor.001.tga'])[0],
                         'left_coat_basecolor.001.tga')

    def test_duplicates_and_unsafe(self):
        choices = ['a/tex/eye.png','b/hair/eye.png']
        self.assertEqual(resolve_texture('tex/eye.jpg','m.pmx',choices)[0],choices[0])
        for name in ('eye.jpg','../../eye.png','C:eye.png','/eye.png','...\x00.png'):
            with self.assertRaises(ValueError):
                resolve_texture(name,'hero/m.pmx',choices)

    def test_reference_and_manual_mapping(self):
        files = {'m.pmx':_sample(),'t/彩_Albedo.001.PNG':mesh.WHITE}
        obj,images,notes = mesh.convert(files,dict(repair=True))
        self.assertEqual(images[obj['materials'][0]['texture']],mesh.WHITE)
        self.assertIn('贴图修复',notes[0])
        files['s/彩_albedo.png'] = mesh.WHITE
        with self.assertRaisesRegex(ValueError,'不唯一'):
            mesh.convert(files,dict(repair=True))
        _,_,notes = mesh.convert(files,dict(repair=True,texture_map={'衣服\\彩.png':'s/彩_albedo.png'}))
        self.assertIn('指定映射',notes[0])
        with self.assertRaises(ValueError):
            mesh.convert(files,dict(texture_map={'衣服\\彩.png':'../file.png'}))

    def test_missing_fallback_and_corrupt_rejection(self):
        files={'m.pmx':_sample()}
        with self.assertRaisesRegex(ValueError,'未找到'):
            mesh.convert(files,{})
        obj,images,notes=mesh.convert(files,dict(repair=True))
        self.assertIn('改用材质色',notes[0])
        self.assertEqual(obj['materials'][0]['rgba'],[.5,.25,1.,.75])
        self.assertEqual(list(images.values()),[mesh.WHITE])
        with self.assertRaises(ValueError):
            mesh.convert(dict(files,**{'彩.jpg':b'not an image'}),dict(repair=True))


class Live(unittest.TestCase):
    def setUp(self):
        a,b=demo()
        self.m=mesh.convert({'x.pmx':a,'x.vmd':b},{})[0]

    def test_topology_is_independent_of_display_sampling(self):
        old = mesh.encoded(self.m)
        points = []
        s = topology(self.m,{},points)
        self.assertEqual(len(points),50)
        self.assertEqual(len(s['soft'][0]['pins']),5)
        self.assertEqual(set(s['soft'][0]['faces']),set(range(50)))
        self.assertEqual(old,mesh.encoded(self.m))
        self.m.update(physics='rigid',terrain=False)
        s = topology(self.m,{},[])
        self.assertFalse(s['soft'] or s['boxes'])
        self.m.update(physics='off')
        self.assertIsNone(topology(self.m,{},[]))

    def test_unknown_session_and_steps(self):
        pool=PreviewPool()
        self.addCleanup(pool.close)
        for n in [0,-1,True,7,1.3]:
            with self.assertRaises(ValueError):
                pool.frame(dict(session='not-registered',steps=n))

    @unittest.skipUnless(sys.platform=='win32' and platform.machine().lower() in ('amd64','x86_64'),
                         'Native engine requires Windows x64')
    def test_real_worker_and_reset(self):
        points = []
        spec=topology(self.m,{},points)
        pool=PreviewPool()
        self.addCleanup(pool.close)
        key=pool.register(spec)
        poses=[x for b in spec['bodies'] for x in (*b['pos'],0,0,0,1)]
        nodes=[[x for j in f['ids'] for x in points[j][:3]] for f in spec['soft']]
        q=dict(session=key,steps=3,poses=poses,nodes=nodes)
        start=pool.frame(q)
        for _ in range(60):
            r=pool.frame(q)
        self.assertEqual(r['ticks'],180)
        self.assertEqual(r['hash'],checked_binary(ROOT)[1])
        self.assertGreater(r['clothHits'],0)
        self.assertNotEqual(r['nodes'],start['nodes'])
        for i in spec['soft'][0]['pins']:
            self.assertEqual(nodes[0][3*i:3*i+3],r['nodes'][0][3*i:3*i+3])
        self.assertEqual(pool.frame(dict(q,steps=0))['ticks'],180)
        with self.assertRaisesRegex(ValueError,'地形'):
            pool.frame(dict(q,terrain='custom',boxes=[[0]*6]))
        scenes = {}
        for terrain in ('slab','stairs','wall','none','flat'):
            t = dict(q,terrain=terrain,steps=6)
            self.assertEqual(pool.frame(t)['ticks'],0)
            for _ in range(24):
                scenes[terrain] = pool.frame(t)
            self.assertEqual(scenes[terrain]['ticks'],144)
        self.assertEqual(scenes['none']['clothHits'],0)
        self.assertGreater(scenes['flat']['clothHits'],0)
        self.assertGreater(scenes['slab']['clothHits'],0)
        self.assertNotEqual(scenes['slab']['nodes'],scenes['flat']['nodes'])
        self.assertEqual(pool.frame(dict(q,reset=True))['ticks'],0)
        with self.assertRaises(ValueError):
            pool.frame(dict(q,nodes=[[]]))
        self.assertFalse(pool.entries)
        with self.assertRaises(ValueError):
            pool.frame(q)
        # Invalid data or native errors must leave the rest of the workbench usable.
        key=pool.register(spec)
        self.assertEqual(pool.frame(dict(q,session=key))['ticks'],0)
        pool.release(key)
        pool.release(key)
        self.assertFalse(pool.entries)
