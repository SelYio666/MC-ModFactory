import base64
import json
import re
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path

from core.studio import Studio
from core.textures import paint
from workbench import server


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.studio = Studio(self.base)
        self.mid = 'sample'
        self.folder = self.base/'projects'/self.mid
        self.data = self.command('create',name='工作台测试')

    def command(self, action, **kwargs):
        return self.studio.dispatch(dict(action=action,mid=self.mid,**kwargs))

    def save(self, **kwargs):
        return self.command('save',project=self.data['project'],rev=self.data['rev'],**kwargs)

    def test_project_backup(self):
        self.data['project']['name'] = '修改'
        self.assertEqual(self.save()['project']['name'],'修改')
        old = next((self.folder/'history').glob('*/project.json'))
        self.assertEqual(json.loads(old.read_bytes())['name'],'工作台测试')

    def test_concurrent_session(self):
        self.data['project']['name'] = '第一次'
        self.save()
        self.data['project']['name'] = '第二次'
        with self.assertRaisesRegex(ValueError,'磁盘'):
            self.save()
        self.assertEqual(self.command('load')['project']['name'],'第一次')

    def test_no_orphan_recipe(self):
        self.data['project']['items'].clear()
        with self.assertRaises(ValueError):
            self.save()
        self.assertEqual(len(self.command('load')['project']['items']),1)

    def test_png_and_restore(self):
        custom = paint(dict(color='#fe982e'),True)
        before = self.data['icons']['crystal']
        self.data = self.save(png=base64.b64encode(custom).decode(),textureId='crystal')
        self.assertIn('crystal',self.data['custom'])
        self.assertNotEqual(before,self.data['icons']['crystal'])
        self.assertEqual(before,self.save(textureId='crystal')['icons']['crystal'])
        self.assertEqual(next((self.folder/'history').glob('*/crystal.png')).read_bytes(),custom)

    def test_bad_png(self):
        with self.assertRaises(ValueError):
            self.save(png='YWJj',textureId='crystal')
        self.assertEqual(self.command('load')['rev'],self.data['rev'])

    def test_local_paths(self):
        with self.assertRaises(ValueError):
            self.command('open',run='../history')
        with self.assertRaises(ValueError):
            self.save(textureId='unrelated')

    def test_background_build(self):
        self.command('build',mode='generate',rev=self.data['rev'])
        for _ in range(200):
            status = self.command('status')
            if status['state']!='running':
                break
            time.sleep(.05)
        self.assertEqual(status['state'],'success',status)
        self.assertEqual(self.command('history')[0]['run'],status['run'])
        self.assertEqual(self.command('verify',run=status['run'])['mode'],'generate')

    def test_http_session(self):
        http = server(root=self.base)
        t = threading.Thread(target=http.serve_forever,daemon=True)
        t.start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        def send(path='/',headers=None):
            c = HTTPConnection('127.0.0.1',http.server_port,timeout=4)
            if headers is None:
                c.request('GET',path)
            else:
                c.request('POST',path,'{"action":"overview"}',headers)
            res = c.getresponse()
            data = res.read()
            c.close()
            return res.status,data
        status,body=send()
        self.assertEqual(status,200)
        self.assertEqual(send('/local.json')[0],404)
        self.assertEqual(send('/api',{})[0],403)
        key = re.search(rb'name="factory" content="([a-f0-9]+)"',body)[1].decode()
        headers = {'Origin':'http://'+http.host,'Content-Type':'application/json','X-Factory':key}
        self.assertEqual(send('/api',headers)[0],200)
        headers['Origin']='https://example.invalid'
        self.assertEqual(send('/api',headers)[0],403)
