import hashlib
import os
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from core.build import ROOT
from core.neoforge import batches, render, pretty
from core.plan import PlanError, parse_tickets, plan_fingerprint
from core.schema import validate
from core.toolchain import environment, wrapper_files, WRAPPER_SHA
from tools.stress import fixture
from tools.package import collect, package


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name)

    def test_chunk_boundary(self):
        for count in [1,63,64,65,1000]:
            calls, defs = batches(['doOne();']*count)
            self.assertEqual(calls.count('registerPart'), (count+63)//64)
            self.assertEqual(defs.count('doOne();'),count)
            for part in defs.split('private static void'):
                self.assertLessEqual(part.count('doOne();'),64)

    def test_1000_works(self):
        p = self.base/'batchsample'
        p.mkdir()
        (p/'project.json').write_bytes(pretty(fixture(1000)))
        _,payload,plan = render(p)
        self.assertEqual(len(plan['tasks']),2002)
        java = {Path(k).stem:v.decode() for k,v in payload.items() if k.endswith('.java')}
        self.assertEqual(java['FactoryMod'].count('private static void registerPart'),16)
        self.assertEqual(java['FactorySmoke'].count('private static void checkPart'),32)
        self.assertEqual(java['FactorySmoke'].count('recipes.byKey('),1000)
        self.assertNotRegex(''.join(java.values()),r'@[A-Z_]+@')

    def test_missing_dependency(self):
        with self.assertRaises(PlanError):
            parse_tickets([dict(id='child',deps=['gone'],route='script',summary='empty')])

    def test_plan_order(self):
        specs = [dict(id=k,deps=[],route='script',summary='sample') for k in ['aa','bb','cc']]
        self.assertEqual(plan_fingerprint(parse_tickets(specs)),plan_fingerprint(parse_tickets(specs[::-1])))

    def test_catalog_local_only(self):
        idx = self.base/'ids.txt'
        with patch('core.schema.CATALOG',idx):
            p = fixture(1)
            validate(p,'batchsample')
            idx.write_text('stone\n',encoding='ascii')
            validate(p,'batchsample')
            p['recipes'][0]['ingredients']=['minecraft:missing']
            with self.assertRaises(ValueError):
                validate(p,'batchsample')

    def test_invalid_syntax_without_catalog(self):
        with patch('core.schema.CATALOG',self.base/'missing'):
            p = fixture(1)
            for item in ['minecraft:air','minecraft:bad:value','minecraft:', 'minecraft: space']:
                p['recipes'][0]['ingredients']=[item]
                with self.assertRaises(ValueError):
                    validate(p,'batchsample')

    def test_wrapper_in_source(self):
        p,files,_ = render(ROOT/'projects'/'sunmint')
        self.assertEqual(p['license'],'MIT')
        self.assertEqual(hashlib.sha256(files['gradle/wrapper/gradle-wrapper.jar']).hexdigest(),WRAPPER_SHA)
        self.assertIn('gradlew',files)
        self.assertIn('gradlew.bat',files)
        self.assertEqual(files['src/main/resources/META-INF/licenses/MC-ModFactory.txt'],(ROOT/'LICENSE').read_bytes())

    def test_tampered_wrapper(self):
        bad = self.base/'gradle/wrapper'
        bad.mkdir(parents=True)
        for name,raw in wrapper_files().items():
            if name.startswith('gradle'):
                (self.base/name).write_bytes(raw)
        (bad/'gradle-wrapper.jar').write_bytes(b'broken')
        with patch('core.toolchain.BASE',self.base), self.assertRaises(ValueError):
            wrapper_files()

    def test_jdk_without_gradle(self):
        jdk = self.base/'fakejdk'
        (jdk/'bin').mkdir(parents=True)
        for name in ('java','javac'):
            (jdk/'bin'/(name+('.exe' if os.name=='nt' else ''))).touch()
        (jdk/'release').write_text('JAVA_VERSION="21.0.1"\nOS_ARCH="amd64"\n')
        with patch.dict(os.environ,{'JAVA_HOME':str(jdk),'GRADLE_USER_HOME':str(self.base/'tmp')},clear=True), \
                patch('core.toolchain.shutil.which',return_value=None):
            with self.assertRaisesRegex(ValueError,'setup'):
                environment(self.base)
            self.assertTrue(Path(environment(self.base,online=True)[0]).name.startswith('gradlew'))
            (jdk/'release').write_text('JAVA_VERSION="17"\nOS_ARCH="amd64"\n')
            with self.assertRaisesRegex(ValueError,'JDK'):
                environment(self.base,online=True)

    def test_source_zip(self):
        files = collect()
        a = package(self.base/'a', files)
        b = package(self.base/'b', files)
        self.assertEqual(a.read_bytes(),b.read_bytes())
        self.assertNotIn('local.json',files)
        self.assertFalse(any(k.startswith(('builds/','.local/','.git/','.work/')) for k in files))
        self.assertEqual([n for n in files if n.endswith('.jar')],['gradle/wrapper/gradle-wrapper.jar'])
        with zipfile.ZipFile(a) as z:
            script = next(n for n in z.namelist() if n.endswith('/gradlew'))
            self.assertTrue((z.getinfo(script).external_attr >> 16) & 0o111)
        with self.assertRaises(ValueError):
            package(self.base/'a',files)
