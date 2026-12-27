"""Offline orchestration tests. Foreman and all Gradle work stay mocked."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from core.build import produce, verify
from core.studio import Studio, atomic, read
from core.neoforge import sha


BLADE={'id':'glass_edge','name':'玻璃剑','color':'#11DDAA'}
YES={'pass':True,'note':'通过'}


class Replies:
    def __init__(self):
        self.answers={'codex':[BLADE], 'kiro':[YES]}
        self.sent=[]
        self.lock=threading.Lock()
        self.waiting=threading.Event()
        self.go=threading.Event()
        self.go.set()

    def submit(self,agent,prompt):
        with self.lock:
            self.sent.append((agent,prompt))
            return f'job-local-{len(self.sent):06d}',Path.cwd()

    def collect(self,agent,job,cwd):
        self.waiting.set()
        if not self.go.wait(4):
            raise ValueError('测试超时')
        result=self.answers[agent].pop(0)
        if isinstance(result,Exception):
            raise result
        return result if result is None or isinstance(result,str) else json.dumps(result)


class AutomaticTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name).resolve()
        self.s=Studio(self.root)
        self.ai=Replies()
        self.s.assistant.client=self.ai
        self.rev=self.s.dispatch(dict(action='create',mid='sample',name='测试'))['rev']
        self.config=self.s.folder('sample')/'project.json'
        self.initial=self.config.read_bytes()
        self.ledger=self.root/'.local/production/sample'
        timer=patch('core.autopilot.POLL_SECONDS',.005)
        timer.start()
        self.addCleanup(timer.stop)
        self.addCleanup(self.shutdown)

    def shutdown(self):
        self.s.autopilot.shutdown()
        self.ai.go.set()
        self.wait()

    def call(self,action,**opts):
        return self.s.dispatch(dict(mid='sample',rev=self.rev,action=action)|opts)

    def plan(self,**opts):
        return self.call('prod_plan',**(dict(routes={'weapon':'codex'},reviewer='kiro',
                                             text='玻璃主题，带测试需求',target='@new',slot='attack')|opts))

    def start(self,b,**opts):
        return self.call('auto_start',**(dict(id=b['id'],plan=b['plan'],proof=b['proof'],
                                              confirmed=True,mode='generate')|opts))

    def wait(self):
        end=time.monotonic()+10
        while self.s.autopilot.busy():
            self.assertLess(time.monotonic(),end)
            time.sleep(.01)
        return self.call('auto_status')

    def test_confirmed_plan_is_required_and_never_downgrades(self):
        self.assertEqual(self.call('auto_status')['state'],'idle')
        b=self.plan()
        for opts in ({'confirmed':False},{'confirmed':1},{'rev':'changed'},{'id':'stale'},
                     {'proof':'changed'}, {'plan':'wrong'}, {'mode':'exec'}, {'online':True},
                     {'online':1},{'repair':'false'}):
            with self.assertRaises(ValueError):
                self.start(b,**opts)
        with self.s.production.lock, self.assertRaises(ValueError):
            self.start(b)
        self.s.job={'state':'running'}
        with self.assertRaises(ValueError):
            self.start(b)
        self.assertFalse(self.ai.sent)

    def test_generated_project_and_receipt_are_real(self):
        self.ai.answers['codex'].insert(0,None)
        b=self.plan()
        self.assertEqual(self.start(b)['state'],'running')
        state=self.wait()
        self.assertEqual(state['state'],'success',state)
        self.assertEqual((state['done'],state['total'],state['run']),(2,2,'r001'))
        for forbidden in ('cwd','prompt','answer','带测试需求'):
            self.assertNotIn(forbidden,json.dumps(state,ensure_ascii=False))
        self.assertEqual(len(self.ai.sent),2)
        self.assertEqual(state['applied'],self.call('load')['rev'])
        self.assertEqual(state['note'],'通过')
        self.assertEqual(read(self.config)['weapons'][0]['id'],'glass_edge')
        self.assertEqual([f.read_bytes() for f in self.config.parent.glob('history/*/project.json')],[self.initial])
        out=self.root/'builds/sample/r001'
        self.assertEqual(verify(out)['mode'],'generate')
        self.assertEqual(read(out/'PRODUCTION.json')['plan'],b['plan'])
        with self.assertRaises(ValueError):
            self.start(b)
        self.assertEqual(Studio(self.root).dispatch(dict(action='auto_status',mid='sample')),state)
        self.call('prod_close',id=b['id'])
        self.assertEqual(self.wait()['state'],'idle')

    def test_dependent_waves_and_review(self):
        first={'id':'base','name':'剑术','parent':'','effect':'power','value':2,'cost':1}
        self.ai.answers.update(codex=[{'id':'pilot','name':'骑士','tree':[first]}],
                               opencode=[{'tree':[dict(first,name='护卫')]}],
                               antigravity=[{'length':10,'tracks':{'head':[[0,1,0,0],[10,0,0,0]]}}])
        self.start(self.plan(routes=dict(character='codex',tree='opencode',animation='antigravity')))
        state=self.wait()
        self.assertEqual(state['state'],'success',state)
        self.assertEqual(state['done'],4)
        self.assertEqual((self.ai.sent[0][0],self.ai.sent[-1][0]),('codex','kiro'))
        self.assertIn('护卫',self.ai.sent[-1][1])
        role=read(self.config)['characters'][0]
        self.assertEqual(role['tree'][0]['name'],'护卫')
        self.assertEqual(role['poses']['attack']['length'],10)

    def test_optional_single_repair_same_provider_only(self):
        self.ai.answers['codex'].insert(0,'private-invalid')
        self.start(self.plan(),repair=True)
        state=self.wait()
        self.assertEqual(state['state'],'success',state)
        self.assertTrue(state['repaired'])
        self.assertEqual([a for a,_ in self.ai.sent],['codex','codex','kiro'])
        self.assertIn('重新生成',self.ai.sent[1][1])
        self.assertNotIn('private-invalid',self.ai.sent[1][1])
        row=self.call('prod_status')['rows'][0]
        self.assertEqual(row['previous'],['job-local-000001'])

    def test_repair_not_recursive(self):
        self.ai.answers['codex']=[{},'oops',BLADE]
        self.start(self.plan(),repair=True)
        self.assertEqual(self.wait()['state'],'failed')
        self.assertEqual(len(self.ai.sent),2)
        self.assertEqual(self.config.read_bytes(),self.initial)

    def test_failure_is_not_retried_by_default_or_on_restart(self):
        self.ai.answers['codex']=[{},BLADE]
        self.start(self.plan())
        self.assertEqual(self.wait()['state'],'failed')
        b=self.call('prod_status')
        with self.assertRaises(ValueError):
            self.start(b,repair=True)
        self.assertEqual(len(self.ai.sent),1)
        self.assertEqual(self.config.read_bytes(),self.initial)

    def test_ambiguous_submit_and_unknown_result_do_not_retry(self):
        with patch.object(self.ai,'submit',side_effect=OSError('lost')) as submit:
            b=self.plan()
            self.start(b,repair=True)
            self.assertEqual(self.wait()['state'],'failed')
            with self.assertRaises(ValueError):
                self.call('prod_send',id=b['id'],proof=b['proof'])
            self.assertEqual(submit.call_count,1)
            self.call('prod_close',id=b['id'])
        self.ai.answers['codex']=[ValueError('工单来源与本次请求不一致')]
        self.start(self.plan(),repair=True)
        self.assertEqual(self.wait()['state'],'failed')
        self.assertEqual(len(self.ai.sent),1)

    def test_local_file_errors_do_not_rebill(self):
        with patch('core.production.check_answer',side_effect=OSError('template missing')):
            self.start(self.plan(),repair=True)
            state=self.wait()
        self.assertEqual(state['state'],'failed')
        self.assertFalse(state['repaired'])
        self.assertEqual(len(self.ai.sent),1)

    def test_save_success_survives_approval_write_failure(self):
        def fail_receipt(path,data):
            if path.suffix=='.approved':
                raise OSError('no space')
            atomic(path,data)
        with patch('core.production.atomic',side_effect=fail_receipt), patch('core.studio.produce') as build:
            self.start(self.plan())
            state=self.wait()
            build.assert_not_called()
        self.assertEqual(state['state'],'failed')
        self.assertEqual(state['applied'],self.call('load')['rev'])
        self.assertTrue(self.call('prod_status')['stale'])
        self.assertEqual([f.read_bytes() for f in self.config.parent.glob('history/*/project.json')],[self.initial])

    def test_invalid_or_rejected_review_never_retried_or_applied(self):
        for answer in ({'pass':False,'note':'拒绝'}, {'pass':'yes','note':'错误'}):
            self.ai.answers={'codex':[BLADE],'kiro':[answer]}
            b=self.plan()
            self.start(b,repair=True)
            state=self.wait()
            self.assertEqual(state['state'],'failed')
            self.assertFalse(state['applied'] or state['repaired'])
            self.call('prod_close',id=b['id'])
            self.assertEqual(self.config.read_bytes(),self.initial)
        self.assertEqual(len(self.ai.sent),4)

    def test_stop_while_reviewing_prevents_save_and_can_resume(self):
        self.ai.answers['codex']=[BLADE]
        b=self.plan()
        self.call('prod_send',id=b['id'],proof=b['proof'])
        b=self.call('prod_poll',id=b['id'])
        self.ai.waiting.clear()
        self.ai.go.clear()
        self.start(b)
        self.assertTrue(self.ai.waiting.wait(4))
        self.assertEqual(self.call('auto_status')['stage'],'review')
        self.assertEqual(self.call('auto_stop',id=b['id'])['state'],'stopping')
        self.ai.go.set()
        self.assertEqual(self.wait()['state'],'stopped')
        self.assertEqual(self.config.read_bytes(),self.initial)
        self.start(self.call('prod_status'))
        self.assertEqual(self.wait()['state'],'success')
        self.assertEqual(len(self.ai.sent),2)

    def test_running_lock_and_cross_window_stop(self):
        self.ai.go.clear()
        b=self.plan()
        self.start(b)
        self.assertTrue(self.ai.waiting.wait(4))
        self.assertEqual(self.call('prod_status')['rows'][0]['state'],'running')
        with self.assertRaises(ValueError):
            self.start(b)
        with self.assertRaises(ValueError):
            self.call('build',mode='generate')
        with self.assertRaises(ValueError):
            self.call('save',project=read(self.config))
        with self.assertRaises(ValueError):
            self.call('auto_stop',id='another-batch')
        other=Studio(self.root)
        with self.assertRaises(ValueError):
            other.dispatch(dict(action='prod_close',id=b['id'],mid='sample'))
        self.call('auto_stop',id=b['id'])
        self.ai.go.set()
        self.assertEqual(self.wait()['state'],'stopped')
        self.assertEqual(len(self.ai.sent),1)
        self.assertEqual(self.config.read_bytes(),self.initial)

    def test_restart_never_implicitly_submits(self):
        b=self.plan()
        self.call('prod_send',id=b['id'],proof=b['proof'])
        (self.ledger/'auto.json').write_text(json.dumps(dict(mid='sample',id=b['id'],state='running')),'utf8')
        self.s=Studio(self.root)
        self.s.assistant.client=self.ai
        self.assertEqual(self.call('auto_status')['state'],'interrupted')
        self.assertEqual(len(self.ai.sent),1)
        self.start(self.call('prod_status'))
        self.assertEqual(self.wait()['state'],'success')
        self.assertEqual([a for a,_ in self.ai.sent],['codex','kiro'])

    def test_resume_cannot_swap_a_running_job_behind_confirmation(self):
        b=self.plan()
        ready=self.call('prod_send',id=b['id'],proof=b['proof'])
        path=self.ledger/'active.json'
        edited=read(path)
        edited['rows'][0]['job']='job-local-999999'
        path.write_text(json.dumps(edited),'utf8')
        with self.assertRaises(ValueError):
            self.start(ready)
        self.assertFalse(self.ai.waiting.is_set())
        self.assertEqual(len(self.ai.sent),1)

    def test_changed_project_stops_before_next_wave(self):
        self.ai.go.clear()
        self.start(self.plan())
        self.assertTrue(self.ai.waiting.wait(4))
        self.config.write_bytes(self.initial+b' ')
        self.ai.go.set()
        self.assertEqual(self.wait()['state'],'failed')
        self.assertEqual(len(self.ai.sent),1)
        self.assertEqual(self.config.read_bytes(),self.initial+b' ')

    def test_failure_does_not_bill_standalone_auto_diagnosis(self):
        def failed(root,mid,mode,online,on_start):
            on_start(root/'builds'/mid/'r001')
            raise ValueError('compile error\npassword=hidden')
        self.call('ai_auto',agent='kiro')
        with patch('core.studio.produce',side_effect=failed) as runner:
            self.start(self.plan(),mode='test',online=True)
            state=self.wait()
            self.assertEqual(runner.call_args.args[2:],('test',True))
        self.assertEqual(state['state'],'failed')
        self.assertTrue(state['applied'])
        self.assertNotIn('hidden',state['message'])
        self.assertEqual(state['run'],'r001')
        self.assertFalse(self.s.job.get('ai_pending') or self.s.job.get('ai_job'))
        self.assertEqual(len(self.ai.sent),2)

    def test_generate_cannot_be_misreported_as_passing_gametest(self):
        def substituted(root,mid,mode,online,on_start):
            return produce(root,mid,'generate',False,on_start)
        with patch('core.studio.produce',side_effect=substituted):
            self.start(self.plan(),mode='test')
            state=self.wait()
        self.assertEqual(state['state'],'failed')
        self.assertEqual(self.s.job['state'],'failed')
        self.assertEqual(state['stage'],'verify')

    def test_wrong_receipt_blocks_success(self):
        def tamper(directory):
            report=verify(directory)
            file=directory/'PRODUCTION.json'
            receipt=read(file)
            receipt['tasks'][0]['job']='a'*64
            file.write_text(json.dumps(receipt),'utf8')
            report['production']=sha(file.read_bytes())
            return report
        with patch('core.studio.verify',side_effect=tamper):
            self.start(self.plan())
            state=self.wait()
        self.assertEqual(state['state'],'failed')
        self.assertEqual(state['stage'],'verify')
