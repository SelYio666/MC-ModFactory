import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.neoforge import render, check_item_atlas
from core.preflight import inspect_project
from core.schema import read
from core.studio import Studio

ROOT = Path(__file__).resolve().parents[1]


class BetaTests(unittest.TestCase):
    def test_item_sprite_outside_atlas_even_when_png_exists(self):
        base = 'src/main/resources/assets/demo/'
        model = base+'models/item/blade.json'
        for ref in ['factory/blade', 'item/missing']:
            files = {model: json.dumps({'textures': {'body': 'demo:'+ref}}),
                     base+'textures/factory/blade.png': b'x'}
            with self.assertRaisesRegex(ValueError, '图集'):
                check_item_atlas(files, 'demo')

    def test_ship_all_custom_blades_in_atlas(self):
        p, files, _ = render(ROOT/'projects/sunmint')
        base = 'src/main/resources/assets/sunmint/'
        weapons = [w['id'] for w in p['weapons'] if 'model' in w]
        self.assertGreaterEqual(len(weapons), 3)
        for key in weapons:
            tex = json.loads(files[base+'models/item/'+key+'.json'])['textures']
            self.assertEqual(tex['body'], 'sunmint:item/factory/'+key)
            self.assertIn(base+'textures/item/factory/'+key+'.png', files)

    def test_no_false_combat_warnings_for_small_project(self):
        rows = inspect_project(dict(items=[{}],license='MIT'),dict(ok=True))
        self.assertTrue(all(r['level']=='ok' for r in rows))

    def test_checks_warn_without_stopping_source_generation(self):
        p = read(ROOT/'projects/sunmint/project.json')
        p['characters'] = p['characters'][:1]
        role = p['characters'][0]
        role['startPoints'] = 0
        role['battle']['capacity'] = 5
        role['model']['bones'] = [b for b in role['model']['bones'] if b['id']!='grip']
        rows = inspect_project(p,dict(ok=False))
        self.assertEqual({r['title'] for r in rows if r['level']=='warn'},
                         {'换人连携','天赋树','模型握点','角色战技'})
        self.assertEqual([r['title'] for r in rows if r['level']=='error'],['构建环境'])

    def test_demo_without_custom_model_uses_vanilla_hands(self):
        p = read(ROOT/'projects/sunmint/project.json')
        rows = inspect_project(p,dict(ok=True))
        self.assertTrue(all(r['level']=='ok' for r in rows))


class RestoreTests(unittest.TestCase):
    def setUp(self):
        base = TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.studio = Studio(base.name)
        self.original = self.run_cmd('create',name='初稿')
        self.saved = self.run_cmd('save',rev=self.original['rev'],
                                  project=dict(self.original['project'],name='改名'))
        self.key = self.run_cmd('backups')[0]['key']

    def run_cmd(self, action, **args):
        return self.studio.dispatch(dict(action=action,mid='sample',**args))

    def test_restore_makes_an_undo_copy(self):
        folder = self.studio.folder('sample')
        tex = folder/'textures'
        tex.mkdir(exist_ok=True)
        (tex/'independent.png').write_bytes(b'unchanged')
        data = self.run_cmd('restore',key=self.key,rev=self.run_cmd('load')['rev'])
        self.assertEqual(data['project'],self.original['project'])
        self.assertEqual((tex/'independent.png').read_bytes(),b'unchanged')
        self.assertEqual({r['name'] for r in self.run_cmd('backups')},{'初稿','改名'})

    def test_conflicts_leave_disk_intact(self):
        with self.assertRaisesRegex(ValueError,'更改'):
            self.run_cmd('restore',key=self.key,rev=self.original['rev'])
        self.studio.job = dict(state='running')
        with self.assertRaisesRegex(ValueError,'构建进行中'):
            self.run_cmd('restore',key=self.key,rev=self.saved['rev'])
        self.assertEqual(len(self.run_cmd('backups')),1)
        self.assertEqual(self.run_cmd('load')['project']['name'],'改名')

    def test_check_includes_release_findings(self):
        data = self.run_cmd('check',rev=self.saved['rev'])
        self.assertIn('构建环境', {r['title'] for r in data['checks']})
        self.assertIn('物品与方块贴图', {r['title'] for r in data['checks']})
