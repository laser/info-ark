"""No downloads or model installation required."""
import http.client
import json
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import home
import packs


class Publication(unittest.TestCase):
    def test_private_content_stays_out(self):
        for name,url in packs.FILES.items():
            for value in (name,url):
                self.assertFalse(value.lower().split('?')[0].endswith(('.pdf','.epub')),value)
        if (ROOT/'.git').exists():
            names=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT,text=True)
            for name in names.split('\0'):
                self.assertFalse(name.startswith(('models/','library/','cache/','installers/','logs/')),name)
                self.assertFalse(name.lower().endswith(('.pdf','.epub','.zim','.gguf','.safetensors','.mbtiles')),name)
        self.assertNotIn('.pdf',(ROOT/'manifests/library.sha256').read_text().lower())


class Home(unittest.TestCase):
    def setUp(self):
        with patch('socket.getfqdn',side_effect=AssertionError('Offline startup attempted DNS')):
            server=home.LocalServer((home.HOST,0),home.Handler)
        self.manager=server.manager=home.Manager(False)
        self.server=server
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def request(self,path,headers=None,body=None):
        client=http.client.HTTPConnection(*self.server.server_address,timeout=5)
        try:
            common={'Host':'127.0.0.1:18740','Origin':home.URL,
                    'Content-Type':'application/json','X-Home-Token':self.manager.token}
            client.request('GET' if body is None else 'POST',path,
                           json.dumps(body) if body else None,common | (headers or {}))
            response=client.getresponse()
            return response.status,response.read()
        finally:
            client.close()

    def test_static_allowlist_and_host(self):
        for path in ('/','/home.js','/home.css','/ridge.svg'):
            self.assertEqual(self.request(path)[0],200)
        self.assertEqual(self.request('/../scripts/home.py')[0],404)
        self.assertEqual(self.request('/status',{'Host':'example.org'})[0],403)
        self.assertFalse(json.loads(self.request('/status')[1])['downloads'])

    def test_actions(self):
        install=dict(action='install',key='docs')
        with patch.object(self.manager,'spawn') as spawn,patch.object(home,'installed',return_value=False):
            self.assertEqual(self.request('/action',body=install)[0],400)
            self.manager.downloads=True
            for bad in ({'Origin':'https://example.org'},{'X-Home-Token':'wrong'}):
                self.assertEqual(self.request('/action',bad,install)[0],403)
            self.assertEqual(self.request('/action',body=dict(action='install',key='../bad'))[0],400)
            spawn.assert_not_called()
            spawn.return_value.poll.return_value=None
            self.assertEqual(self.request('/action',body=install)[0],200)
            self.assertEqual(self.request('/action',body=install)[0],400)
            spawn.assert_called_once_with('install-docs',[home.PY,'-IB','scripts/packs.py','docs'])
