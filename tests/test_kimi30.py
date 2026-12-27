import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.foreman import AGENTS, Foreman


class KimiTests(unittest.TestCase):
    def setUp(self):
        self.client = Foreman(Path(tempfile.gettempdir()))
        self.folder = Path(tempfile.mkdtemp(prefix='kimi-cwd-'))
        self.addCleanup(lambda: self.folder.rmdir() if self.folder.exists() else None)
        self.job = 'job-kimi1234-abcdef'
        self.info = dict(agents=[dict(id='doubao_work', label='a'), dict(id='doubao_kimi', label='b')], message='m')

    def done(self, **kw):
        data = dict(jobId=self.job, agent='doubao_kimi', cwd=str(self.folder), status='done',
                    model='person-kimi-k3-2-flash', output=' 结果正文 ')
        data.update(kw)
        return data

    def test_entry_and_original_preserved(self):
        self.assertEqual(AGENTS['doubao_kimi'], ('豆包工作 · Kimi K3.2 Flash', None))
        self.assertEqual(AGENTS['doubao_work'], ('豆包工作 · DeepSeek V4.1 Flash', None))
        with patch.object(self.client, 'command', return_value=dict(agents=[
                dict(agent='doubao_kimi', available=True), dict(agent='doubao_work', available=True)])):
            self.assertEqual([a['id'] for a in self.client.info()['agents']], ['doubao_work', 'doubao_kimi'])

    def test_submit_omits_model_for_kimi_and_doubao_work(self):
        for agent in ('doubao_kimi', 'doubao_work'):
            with patch.object(self.client, 'info', return_value=self.info), \
                 patch.object(self.client, 'command', return_value=dict(job_id=self.job)) as cmd:
                job, cwd = self.client.submit(agent, '提示内容')
                self.addCleanup(lambda p=cwd: p.exists() and p.rmdir())
                self.assertEqual(job, self.job)
                self.assertEqual(cmd.call_args[0], ('submit.mjs', agent, '提示内容', str(cwd)))

    def test_collect_requires_exact_model_before_output(self):
        with patch.object(self.client, 'command', return_value=self.done()) as cmd:
            self.assertEqual(self.client.collect('doubao_kimi', self.job, self.folder), '结果正文')
            self.assertEqual(cmd.call_args[0], ('foreman.mjs', 'collect', self.job))
        for wrong in ('kimi-k3.2-flash', 'PERSON-KIMI-K3-2-FLASH', '', None):
            data = self.done(model=wrong, output='不可返回', token='tok-secret', error='password=secret')
            with patch.object(self.client, 'command', return_value=data):
                with self.assertRaises(ValueError) as ctx:
                    self.client.collect('doubao_kimi', self.job, self.folder)
            msg = str(ctx.exception)
            self.assertIn('模型', msg)
            self.assertIn('person-kimi-k3-2-flash', msg)
            self.assertIn('3065', msg)
            for leak in ('不可返回', 'tok-secret', 'secret'):
                self.assertNotIn(leak, msg)

    def test_doubao_work_keeps_legacy_collect_behavior(self):
        data = self.done(agent='doubao_work', model='other', output='旧入口正文')
        with patch.object(self.client, 'command', return_value=data):
            self.assertEqual(self.client.collect('doubao_work', self.job, self.folder), '旧入口正文')

    def test_old_foreman_and_unavailable_have_guidance(self):
        old = dict(agents=[dict(id='doubao_work', label='a')], message='m')
        with patch.object(self.client, 'info', return_value=old), \
             patch.object(self.client, 'command') as cmd:
            with self.assertRaises(ValueError) as ctx:
                self.client.submit('doubao_kimi', '提示')
            cmd.assert_not_called()
        msg = str(ctx.exception)
        for word in ('旧版', 'Foreman', '升级', '3065', '授权'):
            self.assertIn(word, msg)
        with patch.object(self.client, 'info', return_value=self.info), \
             patch.object(self.client, 'command', return_value=dict(error='token=secret')):
            with self.assertRaises(ValueError) as ctx:
                self.client.submit('doubao_kimi', '提示')
            self.assertIn('旧版', str(ctx.exception))
            self.assertIn('Foreman', str(ctx.exception))
            self.assertNotIn('secret', str(ctx.exception))
            self.assertNotIn('token', str(ctx.exception))

    def test_service_and_auth_failures_are_safe(self):
        for status in ('failed', 'error', 'cancelled'):
            data = self.done(status=status, output='不可返回', token='tok-secret', error='password=secret')
            with patch.object(self.client, 'command', return_value=data):
                with self.assertRaises(ValueError) as ctx:
                    self.client.collect('doubao_kimi', self.job, self.folder)
            msg = str(ctx.exception)
            for word in ('3065', '授权', '模型'):
                self.assertIn(word, msg)
            for leak in ('不可返回', 'tok-secret', 'secret', 'password'):
                self.assertNotIn(leak, msg)
        with patch.object(self.client, 'command', side_effect=ValueError('token=secret 诊断')):
            for call in (lambda: self.client.submit('doubao_kimi', '提示'),
                         lambda: self.client.collect('doubao_kimi', self.job, self.folder)):
                with self.assertRaises(ValueError) as ctx:
                    call()
                msg = str(ctx.exception)
                self.assertIn('3065', msg)
                self.assertNotIn('secret', msg)
                self.assertNotIn('诊断', msg)


if __name__ == '__main__':
    unittest.main()
