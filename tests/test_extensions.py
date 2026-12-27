import json
import struct
import tempfile
import unittest
from pathlib import Path

from core.extensions import DEFAULTS, GROUPS, ROOT, discover, install, check_manifest
from core.neoforge import render
from core.schema import validate, read
from core.studio import Studio


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.demo = ROOT/'projects'/'sunmint'
        self.project = read(self.demo/'project.json')
        self.example = (ROOT/'examples'/'aurora.json').read_text('utf8')

    def test_builtin_presets(self):
        packs = {p['id']: p for p in discover(ROOT)['list']}
        for name, group, count in zip(DEFAULTS, GROUPS, [5, 4, 3]):
            rows = packs[name]['presets']
            self.assertEqual(len(rows), count)
            self.assertEqual({x['group'] for x in rows}, {group})

    def test_installer_does_not_overwrite(self):
        self.assertEqual(install(self.root, self.example), 'aurora')
        file = self.root/'plugins/aurora/plugin.json'
        before = file.read_bytes()
        with self.assertRaises(ValueError):
            install(self.root, self.example.replace('1.0.0', '1.1.0'))
        self.assertEqual(file.read_bytes(), before)

    def test_bad_manifests_do_not_hide_valid_presets(self):
        install(self.root, self.example)
        for name, data in [('bad', '{'), ('mismatch', self.example)]:
            path = self.root/'plugins'/name
            path.mkdir()
            (path/'plugin.json').write_text(data, encoding='utf8')
        result = discover(self.root)
        self.assertEqual(len(result['errors']), 2)
        self.assertEqual([p['id'] for p in result['list']], ['aurora'])

    def test_reject_bad_plugins(self):
        obj = json.loads(self.example)
        for fields in [dict(api=True), dict(api=2), dict(id='../bad'), dict(id='nul'),
                       dict(script='run.py'), dict(presets=[]), dict(presets=obj['presets']*2)]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                check_manifest({**obj, **fields})
        for bad in ['{"id":"one","id":"two"}', ' '*262145]:
            with self.assertRaises(ValueError):
                install(self.root, bad)
        self.assertFalse((self.root/'plugins').exists())

    def test_plugin_snapshots(self):
        studio = Studio(self.root)
        studio.dispatch(dict(action='install', text=self.example))
        state = studio.dispatch(dict(action='create', mid='iceland', name='雪原'))
        project = state['project']
        project['plugins'] = ['aurora']
        for row in discover(self.root)['list'][0]['presets']:
            project[row['group']] = [row['entry']]
        state = studio.dispatch(dict(action='save', mid='iceland', rev=state['rev'], project=project))
        project['plugins'] = []
        studio.dispatch(dict(action='save', mid='iceland', rev=state['rev'], project=project))
        (self.root/'plugins/aurora/plugin.json').unlink()
        project, files, _ = render(self.root/'projects/iceland')
        self.assertEqual(project['plugins'], [])
        for name in ('aurora_cow','aurora_crown','aurora_lance'):
            self.assertIn('src/main/resources/assets/iceland/textures/item/'+name+'.png', files)

    def test_property_limits(self):
        for group, field, bad in [('weapons','speed',0), ('weapons','damage',True),
                ('weapons','reach',9), ('weapons','material','crystal'), ('armor','defense',3.1),
                ('armor','resistance',2), ('armor','slot','shield'), ('mobs','health',0),
                ('mobs','drop','slate_guard'), ('mobs','drop','unknown'), ('mobs','drop','minecraft:air'),
                ('mobs','species','cow'), ('mobs','speed',float('nan'))]:
            p = read(self.demo/'project.json')
            p[group][0][field] = bad
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                validate(p, 'sunmint')

    def test_gear_cannot_stack(self):
        for result in ['dawn_sword','prism_boots']:
            self.project['recipes'] = [dict(id='test',type='shapeless',ingredients=['sun_shard'],
                                            result=result,count=2)]
            with self.assertRaises(ValueError):
                validate(self.project, 'sunmint')

    def test_id_clash(self):
        self.project['mobs'][0]['id'] = 'dawn_sword'
        with self.assertRaises(ValueError):
            validate(self.project, 'sunmint')

    def test_generated_resources(self):
        _, files, plan = render(self.demo)
        root = 'src/main/resources/'
        assets = root+'assets/sunmint/'
        for mob, size in [('slate_guard',256), ('dusk_weaver',32), ('citrus_cow',32)]:
            skin = files[assets+'textures/entity/'+mob+'.png']
            self.assertEqual(struct.unpack('>II', skin[16:24]), (256 if mob=='slate_guard' else 64,size))
        table = json.loads(files[root+'data/sunmint/loot_table/entities/slate_guard.json'])
        self.assertEqual(table['pools'][0]['entries'][0]['name'], 'sunmint:sun_shard')
        self.assertLess(plan['order'].index('entry.sun_shard'), plan['order'].index('entry.slate_guard'))
        labels = json.loads(files[assets+'lang/zh_cn.json'])
        self.assertIn('刷怪蛋', labels['item.sunmint.slate_guard'])
        self.assertIn('entity.sunmint.slate_guard',labels)
        for tag, name in [('swords','dawn_sword'),('axes','dawn_axe'),('feet_armor','prism_boots')]:
            data = json.loads(files[root+'data/minecraft/tags/item/'+tag+'.json'])
            self.assertFalse(data['replace'])
            self.assertIn('sunmint:'+name, data['values'])

    def test_legacy_and_single_category(self):
        studio = Studio(self.root)
        p = studio.dispatch(dict(action='create', mid='tiny', name='测试'))['project']
        folder = self.root/'projects/tiny'
        _, files, _ = render(folder)
        self.assertFalse(any('FactoryGear' in k or 'FactoryMob' in k for k in files))
        for group in GROUPS:
            data = dict(p, items=[], blocks=[], recipes=[], **{group:[self.project[group][-1]]})
            (folder/'project.json').write_text(json.dumps(data), encoding='utf8')
            _, files, _ = render(folder)
            self.assertEqual(any('FactoryMobClient' in k for k in files), group=='mobs')
            self.assertEqual(any('FactoryGear' in k for k in files), group!='mobs')
