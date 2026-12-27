import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from core.studio import Studio, ROOT, read
from core.ai_inputs import make_draft, prompt_for
from core.ai_logs import scrub_log
from core.ai_motion import apply_motion, motion_spec
from core.foreman import Foreman


class LocalReplies:
    def __init__(self):
        self.prompts=[]
        self.response=None
        self.count=0
    def info(self):
        return dict(agents=[dict(id='kiro',label='test')],message='test')
    def submit(self,agent,prompt):
        self.prompts.append(prompt)
        return 'job-testing-123456',Path('test')
    def collect(self,*args):
        self.count+=1
        return self.response


class AssistantTests(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.studio=Studio(root.name)
        self.client=LocalReplies()
        self.studio.assistant.client=self.client
        self.folder=self.studio.projects/'sunmint'
        self.folder.mkdir()
        self.file=self.folder/'project.json'
        self.original=(ROOT/'projects/sunmint/project.json').read_bytes()
        self.file.write_bytes(self.original)
        self.project=read(self.file)
        self.rev=self.studio.dispatch(dict(action='load',mid='sunmint'))['rev']
        self.q=dict(agent='kiro',text='新增雪地角色',kind='character')

    def api(self,action,**kw):
        return self.studio.dispatch(dict(action='ai_'+action,mid='sunmint',rev=self.rev,**kw))

    def start(self):
        p=self.api('preview',**self.q)['prompt']
        self.assertFalse(self.client.prompts)
        return self.api('submit',prompt=p,**self.q)['job_id']

    def test_no_change_until_save(self):
        job=self.start()
        self.assertEqual(self.api('status',job_id=job)['status'],'running')
        self.client.response='{"id":"snow_warden","name":"雪卫"}'
        out=self.api('status',job_id=job)
        self.assertEqual(self.api('status',job_id=job),out)
        self.assertEqual(self.client.count,2)
        self.assertEqual(len(self.client.prompts),1)
        self.assertEqual(self.api('recent')[0]['job_id'],job)
        draft=self.api('draft',token=out['token'])
        self.assertEqual(draft['entry']['id'],'snow_warden')
        self.assertNotIn('model',draft['entry'])
        self.assertEqual(self.file.read_bytes(),self.original)
        self.file.write_bytes(self.original+b' ')
        with self.assertRaises(ValueError):self.api('draft',token=out['token'])

    def test_tamper(self):
        p=self.api('preview',**self.q)['prompt']
        with self.assertRaises(ValueError):self.api('submit',prompt=p+'!',**self.q)
        with self.assertRaises(ValueError):self.api('submit',prompt=p,**(self.q|dict(agent='custom')))
        with self.assertRaises(ValueError):self.api('status',job_id='job-other-000000')
        with self.assertRaises(ValueError):self.api('draft',token='')
        self.assertFalse(self.client.prompts)

    def test_invalid_response(self):
        job=self.start()
        self.client.response='{"id":"test","name":"Test","script":"x"}'
        self.assertFalse(self.api('status',job_id=job)['token'])
        self.assertEqual(self.file.read_bytes(),self.original)

    def test_gate(self):
        data={'tree':[dict(id='a',name='剑术',parent='',cost=2,effect='ultimate',value=1)]}
        old=deepcopy(self.project)
        g,i,r=make_draft(old,'tree','characters/tide','',data)
        self.assertEqual((g,i),('characters',0))
        self.assertEqual(r['tree'],data['tree'])
        self.assertEqual(old,self.project)
        old['weapons']=[]
        with self.assertRaisesRegex(ValueError,'战技'):make_draft(old,'tree','characters/tide','',data)

    def test_character_animation(self):
        data=dict(length=10,tracks={'cape':[[0,0,0,0],[10,45,0,0]]},positions={'root':[[0,0,1,0]]})
        g,i,r=make_draft(self.project,'animation','characters/tide','entry',data)
        self.assertEqual(r['model']['clips']['entry'],data)
        self.assertEqual(r['poses'],self.project[g][i]['poses'])
        for bad in [dict(length=1),dict(tracks={}),dict(tracks={'bad':[[0,0,0,0]]}),
                    dict(scales={'root':[[0,0,0,0]]}),dict(tracks={'cape':[[0,1,0,0],[0,2,0,0]]})]:
            with self.assertRaises(ValueError):apply_motion(r,'link',dict(data|bad,positions={}))
        with self.assertRaises(ValueError):motion_spec(self.project['characters'][1],'entry')

    def test_mob_animation(self):
        mob=next(m for m in self.project['mobs'] if m.get('model'))
        target='mobs/'+mob['id']
        data=dict(length=10,tracks={mob['model']['bones'][0]['id']:[[0,0,0,0],[9,10,0,0]]})
        _,_,r=make_draft(self.project,'animation',target,'walk',data)
        self.assertEqual(r['model']['clips']['walk'],data)
        with self.assertRaises(ValueError):make_draft(self.project,'animation',target,'charge',data)
        prompt=prompt_for(self.project,dict(kind='animation',text='轻盈',target=target,slot='walk'))
        self.assertNotIn('sheet',prompt)
        self.assertNotIn('project.json',prompt)

    def test_redact(self):
        log='\n'.join([r'C:\sandbox\tester\private\Example.java:123: error: missing',
                       'Authorization: Bearer abcdef','demo@example.com','https://example.com/?auth=xyz',
                       '-'*5+'BEGIN PRIVATE KEY'+'-'*5,'HIDEME','-----END PRIVATE KEY-----',
                       'Caused by: wrong method','/srv/private/test/Main.kt:25: error: missing'])
        out=scrub_log(log)
        for token in ('tester','private','abcdef','demo@','xyz','HIDEME'):
            self.assertNotIn(token,out)
        self.assertIn('Example.java:123',out)
        self.assertIn('Main.kt:25',out)
        self.assertLessEqual(len(scrub_log(log*800)),6000)

    def test_auto_opt_in(self):
        base=self.studio.root/'builds/sunmint/r013'
        base.mkdir(parents=True)
        (base/'report.json').write_text(json.dumps(dict(state='failed',id='sunmint')))
        (base/'gradle.log').write_text('error: javac Example.java\npassword=private','utf8')
        def failure(*args,on_start):
            on_start(base)
            raise ValueError('bad compile')
        with patch('core.studio.produce',side_effect=failure):
            self.studio.job=dict(mid='sunmint')
            self.studio.run('sunmint','test',False)
            self.assertFalse(self.client.prompts)
            self.api('auto',agent='kiro')
            self.studio.run('sunmint','test',False)
            self.assertNotIn('private',self.client.prompts[0])
            self.assertIn('javac',self.client.prompts[0])
            job=self.studio.status()['ai_job']
            self.client.response='检查依赖'
            self.assertFalse(self.api('status',job_id=job)['token'])
            self.api('auto',agent='')
            self.studio.run('sunmint','test',False)
            self.assertEqual(len(self.client.prompts),1)
        with self.assertRaises(ValueError):self.api('log',run='../../other')
        self.assertEqual(self.file.read_bytes(),self.original)

    def test_missing_foreman(self):
        self.assertEqual(Foreman(self.folder).info()['agents'],[])

    def test_origin_check(self):
        client=Foreman()
        job='job-abc123-123456'
        data=dict(jobId=job,agent='kiro',cwd=str(self.folder),status='done',output='{}',model='wrong')
        with patch.object(client,'command',return_value=data):
            with self.assertRaisesRegex(ValueError,'模型'):client.collect('kiro',job,self.folder)
            with self.assertRaisesRegex(ValueError,'来源'):client.collect('kiro',job,self.folder.parent)
