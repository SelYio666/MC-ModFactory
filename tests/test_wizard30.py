"""Isolated wizard tests: all temporary files stay inside this workspace."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core import wizard
from core.schema import validate
from core.textures import check_png, paint


WORKSPACE = Path(__file__).resolve().parents[1]


class WizardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='.test-wizard-', dir=WORKSPACE)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root / 'projects'
        self.base.mkdir()
        # The partial copy has no complete build toolchain. Only the documented
        # Studio root/projects/lock protocol is needed by this offline module.
        self.studio = SimpleNamespace(root=self.root, projects=self.base, lock=threading.RLock())

    def request(self, action='wizard_preview', **changes):
        return dict(action=action, id='mint_world', name='薄荷世界',
                    template='gem_lamp', **changes)

    def call(self, **changes):
        q = self.request()
        q.update(changes)
        return wizard.dispatch(self.studio, q)

    def test_gallery_matches_previews(self):
        icons = wizard.template_icons()
        self.assertEqual(set(icons), {'weapon', 'mob', 'gem_lamp'})
        for key, images in icons.items():
            self.assertEqual(images, list(self.call(template=key)['icons'].values()))

    def test_all_templates_preview_then_create(self):
        for template in ('gem_lamp', 'weapon', 'mob'):
            with self.subTest(template=template):
                mid = 'mint_' + template
                before = set(self.base.iterdir())
                preview = self.call(id=mid, template=template)
                self.assertEqual(before, set(self.base.iterdir()))
                self.assertEqual(preview['recipes'], validate(preview['project'], mid))
                for group in wizard._GROUPS:
                    for entry in preview['project'][group]:
                        png = base64.b64decode(preview['icons'][entry['id']].split(',')[1])
                        self.assertEqual(check_png(png, entry['id']), paint(entry, group == 'blocks'))
                result = self.call(action='wizard_create', id=mid, template=template)
                self.assertEqual(result, dict(id=mid, created=True, directory='projects/' + mid))
                files = list((self.base / mid).iterdir())
                self.assertEqual([p.name for p in files], ['project.json'])
                self.assertEqual(json.loads(files[0].read_text('utf-8')), preview['project'])

    def test_custom_values_and_recipe(self):
        p = self.call(params=dict(item_name='绿晶', block_name='晶灯', color='#1234ab',
                      light=9, hardness=2.5, resistance=9, recipe_count=6, stack=32))
        self.assertEqual(p['project']['items'][0]['name'], '绿晶')
        self.assertEqual(p['project']['blocks'][0]['light'], 9)
        self.assertEqual(p['recipes']['lamp']['result'], {'id': 'mint_world:lamp', 'count': 6})
        sword = self.call(template='weapon', params=dict(material='gold', damage=19.5, shape='axe'))
        self.assertEqual(sword['recipes']['blade']['key']['M']['item'], 'minecraft:gold_ingot')
        mob = self.call(template='mob', params=dict(species='zombie', damage=6, health=40))
        self.assertEqual(mob['project']['mobs'][0]['damage'], 6)
        self.assertEqual(mob['recipes'], {})

    def test_reject_existing_file_and_empty_or_populated_directory(self):
        for shape in ('file', 'empty', 'populated'):
            with self.subTest(shape=shape):
                mid = 'existing_' + shape
                target = self.base / mid
                if shape == 'file':
                    target.write_bytes(b'keep')
                else:
                    target.mkdir()
                    if shape == 'populated':
                        (target / 'project.json').write_bytes(b'keep')
                for action in ('wizard_preview', 'wizard_create'):
                    with self.assertRaisesRegex(ValueError, '已存在'):
                        self.call(action=action, id=mid)
                if shape == 'file':
                    self.assertEqual(target.read_bytes(), b'keep')
                elif shape == 'empty':
                    self.assertEqual(list(target.iterdir()), [])
                else:
                    self.assertEqual((target / 'project.json').read_bytes(), b'keep')

    def test_bad_ids_and_arbitrary_paths(self):
        bad = ('../escape', '/absolute', 'C:\\escape', 'aa/bb', 'aa\\bb',
               'aa:stream', '..', 'con', 'com1', 'minecraft', 'a', 'UPPER',
               'a' * 33, '中文', 'valid.', 'valid ', '', None, 12)
        for mid in bad:
            with self.subTest(mid=mid), self.assertRaises(ValueError):
                self.call(action='wizard_create', id=mid)
        for key in ('path', 'root', 'directory', 'target', 'project', 'overwrite'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.call(action='wizard_create', **{key: '../escape'})
        self.assertEqual(list(self.base.iterdir()), [])

    def test_invalid_template_parameters_never_write(self):
        cases = [dict(name=x) for x in (' ', 'a\nb', 'x' * 101, None, 15)]
        cases += [dict(template=x) for x in ('missing', None, [], {})]
        cases += [dict(params=x) for x in (None, [], 'x', {'path': '../x'})]
        cases += [dict(params={k: v}) for k, v in (
            ('color', '#fff'), ('color', None), ('light', 16), ('light', True),
            ('stack', 0), ('stack', 2.5), ('hardness', float('nan')),
            ('resistance', float('inf')), ('recipe_count', 65), ('item_name', '\0'))]
        cases += [dict(template='weapon', params={k: v}) for k, v in (
            ('damage', 101), ('speed', 0), ('reach', 9), ('durability', 1.2),
            ('shape', 'laser'), ('material', []))]
        cases += [dict(template='mob', params={k: v}) for k, v in (
            ('species', 'dragon'), ('health', 0), ('damage', 1), ('defense', 31))]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.call(action='wizard_create', **changes)
        self.assertEqual(list(self.base.iterdir()), [])

    def test_transport_mid_never_selects_destination(self):
        (self.base / 'old_project').mkdir()
        result = self.call(action='wizard_create', mid='../old_project', rev='ignored')
        self.assertEqual(result['id'], 'mint_world')
        self.assertEqual(list((self.base / 'old_project').iterdir()), [])

    def test_case_collision(self):
        (self.base / 'Mint_World').mkdir()
        with self.assertRaisesRegex(ValueError, '已存在'):
            self.call(action='wizard_create')

    def test_storage_must_be_projects(self):
        other = self.root / 'other'
        other.mkdir()
        self.studio.projects = other
        with self.assertRaises(ValueError):
            self.call(action='wizard_create')
        self.assertEqual(list(other.iterdir()), [])

    def test_symlink_targets_including_dangling(self):
        other = self.root / 'other'
        other.mkdir()
        for mid, destination in (('linked', other), ('dangling', self.root / 'missing')):
            try:
                (self.base / mid).symlink_to(destination, target_is_directory=True)
            except OSError as exc:
                self.skipTest('当前系统未授予符号链接权限: ' + str(exc))
            with self.assertRaises(ValueError):
                self.call(action='wizard_create', id=mid)
        self.assertEqual(list(other.iterdir()), [])

    def test_linked_projects_root(self):
        other = self.root / 'other'
        other.mkdir()
        self.base.rmdir()
        try:
            self.base.symlink_to(other, target_is_directory=True)
        except OSError as exc:
            self.skipTest('当前系统未授予符号链接权限: ' + str(exc))
        with self.assertRaises(ValueError):
            self.call(action='wizard_create')
        self.assertEqual(list(other.iterdir()), [])

    def test_complete_before_publish_and_cleanup_on_failure(self):
        def fail(stage, target):
            self.assertFalse(target.exists())
            p = json.loads((stage / 'project.json').read_text('utf-8'))
            validate(p, p['id'])
            raise OSError('simulated publication failure')
        with patch.object(wizard, '_publish', side_effect=fail), self.assertRaises(OSError):
            self.call(action='wizard_create')
        self.assertEqual(list(self.base.iterdir()), [])
        with patch.object(wizard.os, 'fsync', side_effect=OSError('disk full')), self.assertRaises(OSError):
            self.call(action='wizard_create')
        self.assertEqual(list(self.base.iterdir()), [])

    def test_destination_appears_at_publication(self):
        publish = wizard._publish
        def competing_writer(stage, target):
            target.mkdir()  # An empty existing directory must also survive.
            return publish(stage, target)
        with patch.object(wizard, '_publish', side_effect=competing_writer):
            with self.assertRaises(ValueError):
                self.call(action='wizard_create')
        self.assertEqual(list((self.base / 'mint_world').iterdir()), [])
        self.assertEqual([p.name for p in self.base.iterdir()], ['mint_world'])

    def test_concurrent_creates_exactly_one_wins(self):
        def create(_):
            # Separate locks emulate separate Studio instances/processes.
            studio = SimpleNamespace(root=self.root, projects=self.base, lock=threading.RLock())
            try:
                wizard.dispatch(studio, self.request(action='wizard_create'))
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sum(pool.map(create, range(6))), 1)
        validate(json.loads((self.base / 'mint_world' / 'project.json').read_text('utf-8')), 'mint_world')
        self.assertEqual(len(list(self.base.iterdir())), 1)

    def test_schema_is_authoritative_and_request_is_not_mutated(self):
        q = self.request(params=dict(color='#abcdef'))
        before = json.dumps(q)
        self.call(params=q['params'])
        self.assertEqual(json.dumps(q), before)
        with patch.object(wizard, 'validate', side_effect=ValueError('schema rejected')):
            with self.assertRaisesRegex(ValueError, 'schema rejected'):
                wizard.dispatch(self.studio, dict(q, action='wizard_create'))
        self.assertEqual(list(self.base.iterdir()), [])

    def test_malformed_requests(self):
        for q in (None, [], {}, {'action': 'wizard_preview'}, dict(self.request(), action='save')):
            with self.subTest(q=q), self.assertRaises(ValueError):
                wizard.dispatch(self.studio, q)


if __name__ == '__main__':
    unittest.main()
