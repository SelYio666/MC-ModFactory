import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout

from core.plan import parse_tickets, PlanError
from core.schema import validate, read, identifier
from core.build import produce, verify, ROOT
from core.neoforge import render, pretty
from core.textures import paint
from factory import create, append_entry


class ProjectTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mid = 'tealcraft'
        with redirect_stdout(io.StringIO()):
            self.folder = create(self.root, self.mid, '青绿色 "小屋" @ID@')
        self.path = self.folder/'project.json'
        self.p = read(self.path)

    def validate(self):
        return validate(self.p,self.mid)

    def generate(self):
        with redirect_stdout(io.StringIO()):
            return produce(self.root,self.mid,'generate')

    def test_namespace(self):
        _, files, _ = render(self.folder)
        self.assertIn('青绿色 \\"小屋\\" @ID@',files['src/main/resources/META-INF/neoforge.mods.toml'].decode())
        self.assertFalse(any(b'mc_cast' in data or b'MC-Factory' in data for data in files.values()))

    def test_reject_unsafe_identifiers(self):
        for value in ['..','Xyz','../x','a:b','con','aux','minecraft','a','aa/b','x'*33]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                identifier(value,True)

    def test_unmodified_existing_project(self):
        old = self.path.read_bytes()
        with self.assertRaises(ValueError):
            create(self.root,self.mid)
        self.assertEqual(self.path.read_bytes(),old)

    def test_block_item_collision(self):
        self.p['blocks'][0]['id'] = 'crystal'
        with self.assertRaisesRegex(ValueError,'重复'):
            self.validate()

    @patch('core.schema.vanilla_items',return_value={'quartz', 'stone'})
    def test_missing_reference(self,_items):
        for ref in ('missing', 'minecraft:air', 'minecraft:cristall', 'other:stone'):
            self.p['recipes'][0]['ingredient'] = ref
            with self.subTest(ref=ref),self.assertRaisesRegex(ValueError,'找不到'):
                self.validate()

    def test_bad_pattern(self):
        for rows in [['C', 'CC'],[' '],['X'],['CCCC'],[]]:
            self.p['recipes'][1]['pattern']=rows
            with self.assertRaises(ValueError):
                self.validate()

    def test_typed_numbers(self):
        for value in (True,16,-2,0.5):
            self.p['blocks'][0]['light']=value
            with self.assertRaises(ValueError):
                self.validate()

    def test_food(self):
        self.p['items'][0]['food']={'nutrition':4,'saturation':float('nan')}
        with self.assertRaises(ValueError):
            self.validate()

    def test_reject_doubled_keys(self):
        self.path.write_text('{"name":"a","name":"b"}')
        with self.assertRaisesRegex(ValueError,'重复'):
            read(self.path)

    def test_unknown_field(self):
        self.p['items'][0]['stak']=5
        with self.assertRaisesRegex(ValueError,'stak'):
            self.validate()

    def test_cooking(self):
        for cook in ['smelting','blasting','smoking','campfire_cooking']:
            self.p['recipes'][0]['type']=cook
            self.assertEqual(self.validate()['crystal']['type'],'minecraft:'+cook)

    def test_shapeless_limit(self):
        r = dict(id='test',type='shapeless',ingredients=['crystal']*10,result='lamp')
        self.p['recipes'].append(r)
        with self.assertRaises(ValueError):
            self.validate()
        r['ingredients'].pop()
        self.assertEqual(len(self.validate()['test']['ingredients']),9)

    def test_stack_limit(self):
        self.p['items'][0]['stack']=8
        self.p['recipes'].append(dict(id='many',type='shapeless',ingredients=['lamp'],count=9,result='crystal'))
        with self.assertRaises(ValueError):
            self.validate()

    def test_plan_cycle(self):
        with self.assertRaises(PlanError):
            parse_tickets([dict(id=a,deps=[b],summary=a,route='script') for a,b in [('a','b'),('b','a')]])

    def test_texture_fingerprint(self):
        _,files,plan=render(self.folder)
        texture = paint(dict(style='ingot',color='#FF2266'),False)
        (self.folder/'textures/crystal.png').write_bytes(texture)
        _,changed,updated=render(self.folder)
        self.assertNotEqual(plan['fingerprint'],updated['fingerprint'])
        self.assertIn(texture,changed.values())
        self.assertNotIn(texture,files.values())

    def test_corrupt_png(self):
        (self.folder/'textures/crystal.png').write_bytes(b'fake')
        with self.assertRaises(ValueError):
            render(self.folder)

    def test_independent_outputs(self):
        a,b=self.generate(),self.generate()
        self.assertNotEqual(a,b)
        self.assertEqual(verify(a),verify(b))
        (b/'source/settings.gradle').write_text('edited')
        with self.assertRaises(ValueError):
            verify(b)
        self.assertEqual(verify(a)['state'],'success')

    def test_menu_backup(self):
        old = self.path.read_bytes()
        with patch('builtins.input',side_effect=['3','tile','灯砖','#CCAACC','13','y']),redirect_stdout(io.StringIO()):
            append_entry(self.folder)
        self.assertEqual(next((self.folder/'history').iterdir()).read_bytes(),old)
        self.assertEqual(read(self.path)['blocks'][-1]['id'],'tile')

    def test_menu_shaped_and_furnace(self):
        for inputs in [['6','triangle','lamp','AA/A.','crystal','1','y'],
                       ['5','blast','crystal','2','minecraft:quartz','100','0.3','y']]:
            with patch('builtins.input',side_effect=inputs),redirect_stdout(io.StringIO()):
                append_entry(self.folder)
        r = validate(read(self.path), self.mid)
        self.assertEqual(r['triangle']['pattern'],['AA','A '])
        self.assertEqual(r['blast']['type'],'minecraft:blasting')

    def test_demo_resources(self):
        _,f,plan=render(ROOT/'projects/sunmint')
        base='src/main/resources/data/sunmint/'
        self.assertEqual(json.loads(f[base+'recipe/recycle.json'])['result'],{'id':'sunmint:sun_shard','count':4})
        self.assertIn(base+'loot_table/blocks/sun_tile.json',f)
        self.assertLess(plan['order'].index('entry.sun_tile'),plan['order'].index('recipe.tile'))

if __name__=='__main__':
    unittest.main()
