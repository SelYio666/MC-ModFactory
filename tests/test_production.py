import json
from pathlib import Path
import tempfile
import threading
import unittest

from core.build import produce, verify
from core.studio import Studio


class MockForeman:
    def __init__(self):
        self.lock=threading.Lock()
        self.sent=[]
        self.answers={}

    def submit(self,agent,prompt):
        with self.lock:
            self.sent.append((agent,prompt))
            return 'job-fake-' + str(len(self.sent)),Path.cwd()

    def collect(self,agent,job,cwd):
        return self.answers.get(job)


class ProductionTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base=Path(d.name).resolve()
        self.s=Studio(self.base)
        self.client=MockForeman()
        self.s.assistant.client=self.client
        self.initial=self.s.dispatch(dict(action='create',mid='sample',name='初始项目'))
        self.rev=self.initial['rev']
        self.path=self.s.folder('sample')/'project.json'
        self.original=self.path.read_bytes()

    def call(self,op,b=None,**kwargs):
        payload=dict(action='prod_'+op,mid='sample',rev=self.rev)
        if b:
            payload.update(id=b['id'],proof=b['proof'])
        return self.s.dispatch(payload|kwargs)

    def plan(self,**values):
        return self.call('plan',**(dict(routes={'mob':'opencode','weapon':'codex'},
            reviewer='antigravity',text='森林主题原创资源',slot='attack',target='@new')|values))

    def wave(self,b,answers):
        b=self.call('send',b)
        for row in b['rows']:
            if row['state']=='running':
                self.client.answers[row['job']]=json.dumps(answers[row['kind']])
        return self.call('poll',b)

    def first(self):
        return self.wave(self.plan(),{'weapon':dict(id='blade',name='长剑',color='#13AB90'),
                                      'mob':dict(id='bat_guard',name='守卫',color='#885A65')})

    def test_review_then_write_and_generate(self):
        b=self.first()
        self.assertEqual(self.path.read_bytes(),self.original)
        self.assertEqual(b['wave'][0]['kind'],'review')
        self.s=Studio(self.base)
        self.s.assistant.client=self.client
        b=self.wave(self.call('status'),{'review':{'pass':True,'note':'合格'}})
        self.assertEqual(self.path.read_bytes(),self.original)
        out=self.call('apply',b)
        self.assertEqual(out['project']['mobs'][0]['id'],'bat_guard')
        self.assertEqual(out['project']['weapons'][0]['id'],'blade')
        self.assertEqual(len(list(self.path.parent.glob('history/*/project.json'))),1)
        dest=produce(self.base,'sample','generate')
        self.assertIn('production',verify(dest))
        self.assertNotIn('森林主题',(dest/'PRODUCTION.json').read_text('utf8'))
        with self.assertRaises(ValueError):
            self.call('apply',b)

    def test_character_then_tree_and_clip(self):
        b=self.plan(routes={'character':'opencode','tree':'codex','animation':'opencode'})
        self.assertEqual([w['kind'] for w in b['wave']],['character'])
        node=dict(id='a',parent='',name='潮',effect='power',value=2,cost=1)
        b=self.wave(b,{'character':dict(id='new_hero',name='骑士',tree=[node])})
        self.assertEqual(set(w['kind'] for w in b['wave']),{'tree','animation'})
        b=self.wave(b,{'animation':dict(length=10,tracks={'head':[[0,1,0,0],[10,0,0,0]]}),
                       'tree':dict(tree=[dict(node,name='星')])})
        self.assertEqual(b['wave'][0]['kind'],'review')
        b=self.wave(b,{'review':{'pass':True,'note':'通过'}})
        role=self.call('apply',b)['project']['characters'][0]
        self.assertEqual(role['tree'][0]['name'],'星')
        self.assertEqual(role['poses']['attack']['length'],10)

    def test_manual_dispatch_and_stale_preview(self):
        b=self.plan()
        with self.assertRaises(ValueError):
            self.call('send',b,proof='wrong')
        self.assertFalse(self.client.sent)
        self.call('send',b)
        with self.assertRaises(ValueError):
            self.call('send',b)
        self.assertEqual(len(self.client.sent),2)
        self.assertEqual(self.call('status')['wave'],[])

    def test_rejected_is_not_writeable(self):
        b=self.wave(self.first(),{'review':{'pass':False,'note':'不匹配'}})
        self.assertFalse(b['wave'])
        with self.assertRaises(ValueError):
            self.call('apply',b)
        self.assertEqual(self.path.read_bytes(),self.original)
        self.call('close',b)
        self.assertIsNone(self.call('status'))

    def test_explicit_retry(self):
        b=self.wave(self.plan(),{'mob':{},'weapon':dict(id='blade',name='长剑',color='#13AB90')})
        self.assertEqual([w['kind'] for w in b['wave']],['mob'])
        self.assertEqual(len(self.client.sent),2)
        b=self.wave(b,{'mob':dict(id='npc',name='守卫',color='#885A65')})
        self.assertEqual(b['wave'][0]['kind'],'review')

    def test_invalid_route_and_missing_dependency(self):
        for opts in [dict(reviewer='codex'),dict(routes={'tree':'codex'}),dict(routes={'mob':'other'})]:
            with self.assertRaises(ValueError):
                self.plan(**opts)
        self.assertFalse(self.client.sent)

    def test_two_processes_cannot_dispatch_same_wave(self):
        from core.production import batch_lock
        b=self.plan()
        with batch_lock(self.base/'.local/production/sample'):
            with self.assertRaisesRegex(ValueError,'其他工作台'):
                self.call('send',b)
        self.assertFalse(self.client.sent)

    def test_expired_send_after_another_tab(self):
        old=self.plan()
        self.call('close',old)
        self.plan()
        with self.assertRaisesRegex(ValueError,'已切换'):
            self.call('send',old)
        self.assertFalse(self.client.sent)

    def test_changed_project(self):
        b=self.plan()
        self.path.write_bytes(self.original+b' ')
        self.assertTrue(self.call('status')['stale'])
        with self.assertRaises(ValueError):
            self.call('send',b)
        self.assertFalse(self.client.sent)

    def test_manifest_in_revision(self):
        b=self.plan()
        (self.path.parent/'assets_manifest.json').write_text('{}')
        self.assertTrue(self.call('status')['stale'])

    def test_audit_bad_file(self):
        with self.assertRaises(ValueError):
            self.call('audit',name='example.py',data='')
        r=self.call('audit',name='test.pmx',data='YWJj')
        self.assertEqual(r['files'][0]['parse_status'],'error')
        self.assertEqual(self.path.read_bytes(),self.original)
