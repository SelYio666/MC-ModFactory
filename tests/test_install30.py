"""Exercise the release's real Windows bootstrap without downloading runtimes."""
import os
import json
from unittest.mock import patch
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENTRY = '一键安装.cmd'


class InstallFiles(unittest.TestCase):
    def test_installed_jdk_and_cache_take_priority_over_adjacent_workshop(self):
        from core.toolchain import environment, WIN
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root = base/'factory'
            private = root/'.local'
            home = private/'jdk21'
            (home/'bin').mkdir(parents=True)
            for tool in ('java', 'javac'):
                (home/'bin'/(tool+'.exe' if WIN else tool)).touch()
            (home/'release').write_text('JAVA_VERSION="21"\nOS_ARCH="amd64"\n', encoding='utf8')
            (base/'MC-Workshop'/'jdk21').mkdir(parents=True)
            (private/'installed-v3').touch()
            (root/'local.json').write_text(json.dumps(dict(jdk=str(home))), encoding='utf8')
            with patch.dict(os.environ, {'FACTORY_WORKSHOP': '', 'GRADLE_USER_HOME': 'shared'}):
                _, env = environment(root, inspect=True)
            self.assertEqual(Path(env['JAVA_HOME']), home)
            self.assertEqual(Path(env['GRADLE_USER_HOME']), private/'gradle')

    def test_manifest_and_pins(self):
        names = set((ROOT/'tools/release-files.txt').read_text('utf8').splitlines())
        self.assertTrue({ENTRY, 'tools/install.ps1', 'INSTALL.md', 'tests/test_install30.py'} <= names)
        self.assertIn('tools\\install.ps1', (ROOT/ENTRY).read_text('ascii'))
        script = (ROOT/'tools/install.ps1').read_bytes()
        self.assertTrue(script.startswith(b'\xef\xbb\xbf'))  # Windows PowerShell reads UTF-8 with a BOM.
        body = script.decode('utf-8-sig')
        self.assertEqual(len(re.findall(r"'[a-f0-9]{64}'", body)), 2)
        self.assertIn('https://www.python.org/ftp/python/', body)
        self.assertIn('https://corretto.aws/downloads/resources/', body)


@unittest.skipUnless(os.name == 'nt', 'Windows installer')
class WindowsInstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.dest = self.base/'应用 副本'

    def install(self, *args, source=ROOT, ok=True):
        env = dict(os.environ)
        env['PATH'] = str(Path(sys.executable).parent) + os.pathsep + env['PATH']
        # Pass the absolute Unicode target through PowerShell's native argument parser.
        ps = Path(env['SYSTEMROOT'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        env['PSMODULEPATH'] = str(ps.parent/'Modules')
        result = subprocess.run([str(ps), '-NoProfile', '-ExecutionPolicy', 'Bypass',
                                 '-File', str(source/'tools/install.ps1'), '-Destination', str(self.dest),
                                 '-Offline', '-NoLaunch', *map(str, args)],
                                capture_output=True, timeout=75, env=env, cwd=self.base)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result

    def test_existing_target_and_path_escape(self):
        self.dest.mkdir()
        important = self.dest/'important.txt'
        important.write_bytes(b'keep')
        self.install('-WorkbenchOnly', ok=False)
        self.assertEqual([important], list(self.dest.iterdir()))
        self.assertEqual(important.read_bytes(), b'keep')
        source = self.base/'release'
        (source/'tools').mkdir(parents=True)
        shutil.copyfile(ROOT/'tools/install.ps1', source/'tools/install.ps1')
        (source/'tools/release-files.txt').write_bytes(
            (ROOT/'tools/release-files.txt').read_bytes() + b'\n../outside.txt\n')
        self.dest = self.base/'other'
        self.install('-WorkbenchOnly', source=source, ok=False)
        self.assertFalse(self.dest.exists())

    def test_corrupt_runtime_and_recovery(self):
        archive = self.base/'python-3.13.17-embed-amd64.zip'
        archive.write_bytes(b'damaged')
        missing = self.install('-PrivateRuntime', ok=False)
        self.assertIn(archive.name.encode(), missing.stderr)
        corrupt = self.install('-PrivateRuntime', '-CacheDirectory', self.base, ok=False)
        self.assertIn(b'SHA-256', corrupt.stderr)
        self.assertFalse((self.dest/'.local/python').exists())
        self.assertTrue((self.dest/'workbench.py').is_file())
        self.assertFalse(list((self.dest/'.local').glob('.mf-install-*')))
        self.assertFalse((self.dest/'local.json').exists())
        self.assertFalse((self.dest/'.local/items-1.21.1.txt').exists())
        project = self.dest/'projects/sunmint/project.json'
        edited = project.read_bytes()+b'\n '
        project.write_bytes(edited)
        config = self.dest/'local.json'
        config.write_bytes(b'{"jdk":"custom"}')
        self.install('-WorkbenchOnly')
        self.assertEqual(project.read_bytes(), edited)
        self.assertEqual(config.read_bytes(), b'{"jdk":"custom"}')
        self.assertFalse((self.dest/'.local/setup-complete').exists())
        self.assertFalse((self.dest/'builds').exists())
        self.assertFalse((self.dest/'.git').exists())


if __name__ == '__main__':
    unittest.main()
