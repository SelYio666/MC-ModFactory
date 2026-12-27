"""Engine selection and release regressions for the generated NeoForge client."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from core import mesh
from core.build import ROOT
from core.mmd import configure
from core.native_lib import checked_binary
from core.neoforge import render
from core.starbud import demo
from core.studio import Studio, digest


class BulletProject(unittest.TestCase):
    def setUp(self):
        area=tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root=Path(area.name).resolve()
        self.folder=self.root/'projects/sunmint'
        self.folder.mkdir(parents=True)
        shutil.copyfile(ROOT/'projects/sunmint/project.json',self.folder/'project.json')
        self.app=Studio(self.root)

    def call(self,action,**kwargs):
        return self.app.dispatch(dict(action='mesh_'+action,mid='sunmint',role='tide',
                                      rev=digest(self.folder),**kwargs))

    def bind(self,**options):
        preview=self.call('preview',**options)
        self.call('apply',token=preview['token'])
        return preview['report']['features']

    def test_automatic_binary_and_licenses(self):
        library='src/main/resources/factory/mod_sunmint/factorybullet.dll'
        self.assertNotIn(library,render(self.folder)[1])
        features=self.bind(demo=True)
        self.assertEqual(features['engine'],'bullet')
        self.assertTrue(features['terrain'])
        files=render(self.folder)[1]
        binary,sha=checked_binary(ROOT)
        self.assertEqual(files[library],binary)
        prefix='src/main/resources/META-INF/licenses/'
        self.assertIn(prefix+'Bullet.txt',files)
        self.assertIn(prefix+'libcxx.txt',files)
        self.assertIn(sha.encode(),files['src/main/java/factory/mod_sunmint/FactoryBullet.java'])
        self.assertEqual(sum(k.endswith('.dll') for k in files),1)

    def test_settings_and_no_binary_for_java_or_off(self):
        self.bind(demo=True)
        features=self.bind(settings_only=True,engine='java',terrain=False,solverIterations=24)
        self.assertEqual(features,self.call('current')['report']['features'])
        files=render(self.folder)[1]
        item=json.loads(files['src/main/resources/assets/sunmint/factory_mesh/tide.json'])
        self.assertEqual((item['engine'],item['terrain'],item['solverIterations']),('java',False,24))
        self.assertFalse(any(k.endswith('.dll') for k in files))
        self.bind(settings_only=True,engine='bullet',physics='off')
        self.assertFalse(any(k.endswith('.dll') for k in render(self.folder)[1]))
        self.bind(settings_only=True,engine='bullet',physics='rigid')
        self.assertTrue(any(k.endswith('.dll') for k in render(self.folder)[1]))

    def test_invalid_solver_inputs(self):
        data=mesh.convert({'hero.pmx':demo()[0]}, {})[0]
        for q in [dict(engine='custom'),dict(engine=''),dict(terrain=1),
                  *(dict(solverIterations=n) for n in (True,3,49,9.5,'14'))]:
            with self.subTest(q=q),self.assertRaises(ValueError):
                configure(copy.deepcopy(data),q)

    def test_damaged_binary(self):
        path=self.root/'native'
        path.mkdir()
        binary,digest=checked_binary(ROOT)
        (path/'factorybullet.sha256').write_text(digest,encoding='ascii')
        with self.assertRaises(ValueError):
            checked_binary(self.root)
        (path/'factorybullet.dll').write_bytes(binary[:-1])
        with self.assertRaisesRegex(ValueError,'摘要'):
            checked_binary(self.root)
        self.assertEqual(digest,hashlib.sha256(binary).hexdigest())
