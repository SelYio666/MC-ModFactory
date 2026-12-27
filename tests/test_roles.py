import base64
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from core.extensions import ROOT
from core.neoforge import render, pretty
from core.roles import BONES, POSES, check_role, check_roles, skin, source
from core.schema import read, validate
from core.studio import Studio
from core.pixels import png
from core.textures import check_png


class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.a=read(ROOT/'examples/tide.character.json')
        self.b=read(ROOT/'examples/ember.character.json')
        self.p=read(ROOT/'projects/sunmint/project.json')

    def test_fixtures(self):
        self.assertEqual(self.p['characters'],[self.a,self.b])
        for r in self.p['characters']:
            check_role(r)
            self.assertEqual(set(r['poses']),set(POSES))
            for clip in r['poses'].values():
                self.assertEqual(set(clip['tracks']),set(BONES))
        self.assertNotEqual(skin(self.a),skin(self.b))

    def test_data_validation(self):
        for patch in [dict(id='../a'),dict(id=''),dict(name=''),dict(hair='#ef'),dict(power=51),
                      dict(guard=-1),dict(killsPerPoint=0),dict(startPoints=True),
                      dict(switchTicks=0),dict(script='no'),dict(tree=None)]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                check_role(dict(self.a,**patch))

    def test_roster(self):
        check_roles(dict(characters=[]))
        with self.assertRaisesRegex(ValueError,'重复'):
            check_roles(dict(characters=[self.a,self.a]))
        with self.assertRaises(ValueError):
            check_roles(dict(characters=[dict(self.a,id='hero'+str(i)) for i in range(9)]))

    def test_hud(self):
        h=self.a['hud']
        for patch in [dict(enabled=1),dict(alpha=-1),dict(color='red'),dict(anchor='center'),
                      dict(energy='yes'),dict(x=555),dict(width=100)]:
            with self.assertRaises(ValueError):
                check_role(dict(self.a,hud=dict(h,**patch)))

    def test_skin(self):
        raw=check_png(skin(self.a),'character')
        r=dict(self.b,skin=base64.b64encode(raw).decode())
        check_role(r)
        self.assertEqual(skin(r),raw)
        self.assertNotIn('skin',json.loads(base64.b64decode(source(r))))
        for bad in ['bad',base64.b64encode(png(32,32,lambda x,y:bytes(4))).decode()]:
            with self.assertRaises(ValueError):
                check_role(dict(r,skin=bad))

    def test_graph(self):
        tree=self.a['tree']
        for patch in [dict(parent='flow'),dict(parent='surge'),dict(parent='ghost'),dict(cost=0),
                      dict(id='heal'),dict(value=-1),dict(effect='script'),dict(name='')]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                check_role(dict(self.a,tree=[dict(tree[0],**patch),*tree[1:]]))
        check_role(dict(self.a,tree=[]))
        with self.assertRaises(ValueError):
            check_role(dict(self.a,tree=tree*2))

    def test_action_dependencies(self):
        with self.assertRaisesRegex(ValueError,'ultimate'):
            check_roles(dict(characters=[self.b]))
        check_roles(dict(characters=[self.b],weapons=self.p['weapons']))
        self.b['tree'][0].update(effect='ultimate',value=1)
        with self.assertRaisesRegex(ValueError,'一个解锁节点'):
            check_role(self.b)

    def test_tracks(self):
        for tracks in [dict(unknown=[]),dict(head=[[0,12,13]]),dict(head=[[20,0,0,0],[20,5,2,1]]),
                       dict(head=[[0,181,0,1]]),dict(body=[[61,0,0,0]]),
                       dict(head=[[i,0,0,0] for i in range(17)])]:
            r=deepcopy(self.a)
            r['poses']['idle']['tracks']=tracks
            with self.assertRaises(ValueError):
                check_role(r)
        self.a['poses']['idle']['tracks']={}
        check_role(self.a)

    def test_studio(self):
        studio=Studio(ROOT)
        self.assertEqual(studio.dispatch(dict(action='role_default')),self.a)
        self.assertEqual(studio.dispatch(dict(action='role_import',role=self.b)),self.b)
        url=studio.dispatch(dict(action='role_skin',color=self.a['color'],hair=self.a['hair']))
        self.assertEqual(base64.b64decode(url.split(',')[1]),skin(self.a))

    def test_asset_wiring(self):
        _,files,_=render(ROOT/'projects/sunmint')
        root='src/main/resources/'
        cfg=json.loads(files[root+'sunmint.roles.mixins.json'])
        self.assertEqual(cfg['client'],['FactorySkinMixin','FactoryPoseMixin'])
        for c in self.p['characters']:
            self.assertEqual(files[root+'assets/sunmint/textures/characters/'+c['id']+'.png'],skin(c))
        for locale in ('en_us','zh_cn'):
            lang=json.loads(files[root+'assets/sunmint/lang/'+locale+'.json'])
            self.assertIn('key.sunmint.tree',lang)
            self.assertIn('key.sunmint.swap',lang)
        for path,data in files.items():
            if path.endswith('.java'):
                self.assertNotRegex(data,rb'@[A-Z_]+@')

    def generated(self,project):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/project['id']
            dest.mkdir()
            (dest/'project.json').write_bytes(pretty(project))
            return render(dest)[1]

    def test_without_characters(self):
        del self.p['characters']
        files=self.generated(self.p)
        self.assertFalse(any('FactoryRole' in k or 'roles.mixins' in k for k in files))
        self.assertFalse(any(b'FactoryRoles' in d for k,d in files.items() if k.endswith('.java')))

    def test_without_gear(self):
        p=dict(id='smallmod',name='Small',version='1.0.0',items=[dict(id='gem',name='Gem')],
               blocks=[],recipes=[],characters=[self.a])
        validate(p,'smallmod')
        files=self.generated(p)
        all_java=b''.join(data for k,data in files.items() if k.endswith('.java'))
        self.assertIn(b'FactoryRoleClient',all_java)
        self.assertIn(b'FactoryMotion',all_java)
        self.assertNotIn(b'FactoryCombo',all_java)
        self.assertNotIn(b'FactoryActions',all_java)

    def test_switch_order_changes_output(self):
        first=self.generated(self.p)
        self.p['characters'].reverse()
        other=self.generated(self.p)
        key='src/main/java/factory/mod_sunmint/FactoryRoles.java'
        self.assertNotEqual(first[key],other[key])
        self.assertIn(source(self.b).encode(),other[key])
