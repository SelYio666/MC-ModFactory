"""Exercise the actual build/receipt path, replacing just Gradle with a local fixture."""
import io
import shutil
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import build
from core.neoforge import pretty, sha
from core.schema import read
from core.textures import paint
from factory import create


PASS = ('FACTORY_GAME_PASS teal\n'
        '[20:31:30] [Server thread/INFO] [minecraft/GameTestServer]: All 1 required tests passed :)\n')


class BuildReceiptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        with redirect_stdout(io.StringIO()):
            self.folder = create(self.root,'teal')
        self.log = PASS
        self.code = 0

    def gradle(self, args, *, cwd, stdout, **kwargs):
        stdout.write(self.log.encode('utf8'))
        if self.code == 0:
            catalog = ['stone','sugar',*(f'item_{i}' for i in range(1000))]
            (cwd/'run/factory-items.txt').write_text('\n'.join(catalog),encoding='utf8')
            libs = cwd/'build/libs'
            libs.mkdir(parents=True)
            with zipfile.ZipFile(libs/'teal-1.0.0.jar','w') as jar:
                jar.writestr('factory/mod_teal/FactoryMod.class',b'fixture')
                src = cwd/'src/main/resources'
                for path in src.rglob('*'):
                    if path.is_file():
                        jar.write(path,path.relative_to(src).as_posix())
        return SimpleNamespace(returncode=self.code)

    def run_build(self,mode='test'):
        with patch('core.build.environment',return_value=('gradle',{})), \
                patch('core.build.subprocess.run',side_effect=self.gradle), redirect_stdout(io.StringIO()):
            return build.produce(self.root,'teal',mode)

    def manifest(self):
        png = self.folder/'textures/crystal.png'
        png.write_bytes(paint(dict(style='ingot',color='#FF2266'),False))
        row = dict(path='textures/crystal.png',license='MIT',origin='fixture',
                   private=False,sha256=sha(png.read_bytes()))
        data = dict(allowed_licenses=['MIT'],assets=[row])
        (self.folder/build.MANIFEST).write_bytes(pretty(data))
        return data

    def test_independent_technical_receipt(self):
        out = self.run_build()
        report = build.verify(out)
        receipt = read(out/build.RECEIPT)
        self.assertEqual(report['factory'],'2.4.0-rc.1')
        self.assertEqual(receipt['scope'],'technical-only')
        self.assertEqual(receipt['assets']['state'],'undeclared')
        self.assertEqual(set(receipt['artifacts']),
                         {'teal-1.0.0.jar','plan.json','source/factory-project.json','gradle.log',build.GAMECHECK})
        for name,digest in receipt['artifacts'].items():
            self.assertEqual(digest,sha((out/name).read_bytes()))
        self.assertEqual(report['receipt_sha256'],sha((out/build.RECEIPT).read_bytes()))
        self.assertTrue(read(out/build.GAMECHECK)['execution']['fresh'])
        copy = shutil.copytree(out,self.root/'relocated')
        shutil.rmtree(out)
        self.assertEqual(build.verify(copy),report)

    def test_verify_detects_each_changed_file(self):
        self.manifest()
        out = self.run_build()
        receipt = read(out/build.RECEIPT)
        self.assertEqual(receipt['assets']['state'],'checked')
        self.assertEqual(receipt['assets']['external_png'],1)
        self.assertEqual(receipt['assets']['sha256'],sha((self.folder/build.MANIFEST).read_bytes()))
        self.assertIn(build.MANIFEST,receipt['artifacts'])
        for name in [*receipt['artifacts'],build.RECEIPT]:
            with self.subTest(name=name):
                path = out/name
                old = path.read_bytes()
                path.write_bytes(old+b' ')
                with self.assertRaises(ValueError):
                    build.verify(out)
                path.write_bytes(old)
        build.verify(out)

    def test_failed_command_cannot_reuse_a_pass_marker(self):
        self.code = 7
        with self.assertRaisesRegex(ValueError,'Gradle'):
            self.run_build()
        out = self.root/'builds/teal/r001'
        self.assertFalse((out/build.RECEIPT).exists())
        self.assertEqual(read(out/build.GAMECHECK)['status'],'FAIL')
        self.assertEqual(read(out/build.GAMECHECK)['execution']['returncode'],7)
        self.assertEqual(read(out/'report.json')['state'],'failed')

    def test_diagnostic_on_early_compilation_failure(self):
        self.log = 'cannot find symbol'
        self.code = 1
        with self.assertRaisesRegex(ValueError,'cannot find symbol'):
            self.run_build()
        self.assertFalse((self.root/'builds/teal/r001'/build.RECEIPT).exists())

    def test_local_and_toolchain_checks_must_both_pass(self):
        for i,text in enumerate([PASS.replace('teal','teal_other'),PASS+'[server/ERROR] issue\n',
                                 PASS+'[GameTest] SKIP other\n',PASS+'[GameTest] FAIL other\n',
                                 'FACTORY_GAME_PASS teal\n[GameTest] PASS only\n'],1):
            with self.subTest(text=text):
                self.log = text
                with self.assertRaises(ValueError):
                    self.run_build()
                self.assertFalse((self.root/f'builds/teal/r{i:03d}'/build.RECEIPT).exists())

    def test_build_and_generate_do_not_grant_release_receipts(self):
        for mode in ('generate','build'):
            out = self.run_build(mode)
            self.assertNotIn('receipt',build.verify(out))
            self.assertFalse((out/build.RECEIPT).exists())
            self.assertFalse((out/build.GAMECHECK).exists())

    def test_unlisted_texture_prevents_build(self):
        self.manifest()
        shutil.copyfile(self.folder/'textures/crystal.png',self.folder/'textures/lamp.png')
        with self.assertRaisesRegex(ValueError,'lamp.png'):
            self.run_build()
        self.assertFalse((self.root/'builds').exists())

    def test_bad_manifest_prevents_build(self):
        for change in [dict(private=True),dict(sha256='0'*64),dict(origin=''),
                       dict(license='authorized_local_only')]:
            with self.subTest(change=change):
                manifest = self.manifest()
                manifest['allowed_licenses'].append('authorized_local_only')
                manifest['assets'][0].update(change)
                (self.folder/build.MANIFEST).write_bytes(pretty(manifest))
                with self.assertRaises(ValueError):
                    self.run_build()
                self.assertFalse((self.root/'builds').exists())
