"""Exercise the installed Pi against an isolated loopback chat completion server."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import packs
import pi_runtime as pi
import terminal
from offline_library import LocalServer


class Completion(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append(payload)
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.end_headers()
        delta=dict(role='assistant',content='LOCAL_OK')
        finish='stop'
        if payload.get('tools') and len(self.server.requests)==1:
            delta=dict(role='assistant',tool_calls=[dict(index=0,id='local_1',type='function',
                function=dict(name='read',arguments=json.dumps(dict(path='sample.txt'))))])
            finish='tool_calls'
        for value,reason in [(delta,None),({},finish)]:
            packet=dict(id='sample',object='chat.completion.chunk',model='qwen',created=0,
                        choices=[dict(index=0,delta=value,finish_reason=reason)])
            self.wfile.write(b'data: '+json.dumps(packet).encode()+b'\n\n')
        self.wfile.write(b'data: [DONE]\n\n')


class Pi(unittest.TestCase):
    def test_profiles(self):
        for key in ('minimal','standard','complete'):
            self.assertIn('pi',packs.PROFILES[key])
        self.assertNotIn('pi',packs.PROFILES['home'])
        self.assertEqual(set(pi.BUILDS),set(packs.BUILDS))

    @unittest.skipUnless(pi.installed(),'Install the Pi pack first')
    def test_portable_modes(self):
        with tempfile.TemporaryDirectory() as tmp, LocalServer(('127.0.0.1',0),Completion) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            folder=Path(tmp)
            (folder/'sample.txt').write_text('TEST_DATA_915')
            with patch.object(pi,'PI',folder/'pi'):
                terminal.configure(f'http://127.0.0.1:{server.server_port}/v1')
                env=dict(HOME=tmp,PATH=f'{pi.NODE.parent}:{pi.TOOLS}:/usr/bin:/bin',
                         PI_CODING_AGENT_DIR=str(pi.PI),PI_OFFLINE='1')
                for agent in (False,True):
                    server.requests=[]
                    proc=subprocess.run(terminal.home.local_command(*pi.command('qwen',agent,'Test')),
                                        cwd=tmp,env=env,capture_output=True,text=True,timeout=30)
                    self.assertEqual(proc.returncode,0,proc.stderr)
                    self.assertIn('LOCAL_OK',proc.stdout)
                    first=server.requests[0]
                    self.assertEqual(first['model'],'qwen')
                    self.assertNotIn('reasoning_effort',first)
                    self.assertEqual(bool(first.get('tools')),agent)
                    if agent:
                        self.assertEqual(len(server.requests),2)
                        self.assertIn('TEST_DATA_915',str(server.requests[-1]['messages']))
            server.shutdown()
