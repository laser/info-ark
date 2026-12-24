import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
if not (Path(__file__).resolve().parents[1]/'.venv/bin/omlx').is_file():
    raise unittest.SkipTest('MLX integration tests')
import workstation as w
from download import check


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        self.server.request_json=json.loads(self.rfile.read(int(self.headers['content-length'])))
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.end_headers()
        for delta,reason in [({'role':'assistant','content':'OAK'},None),({},'stop')]:
            item=dict(id='test',object='chat.completion.chunk',model='qwen',created=0,
                      choices=[dict(index=0,delta=delta,finish_reason=reason)])
            self.wfile.write(b'data: '+json.dumps(item).encode()+b'\n\n')
        self.wfile.write(b'data: [DONE]\n\n')


class Local(unittest.TestCase):
    def test_pi_chat_payload(self):
        with tempfile.TemporaryDirectory(dir=w.CACHE) as d, HTTPServer(('127.0.0.1',0),Handler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.shutdown)
            with patch.object(w,'PI',Path(d)),patch.object(w,'complete',return_value=True),patch.object(w,'BASE','http://127.0.0.1:'+str(server.server_port)):
                w.configure(list(w.MODELS))
                self.assertFalse(json.loads((Path(d)/'settings.json').read_text())['hideThinkingBlock'])
                (Path(d)/'AGENTS.md').write_text('UNRELATED_GUIDANCE')
                proc=subprocess.run(['sandbox-exec','-f',w.CONF/'offline.sb',*w.pi('qwen',False,'Respond OAK')],
                    env=dict(PATH='/usr/bin:/bin:/usr/sbin',PI_CODING_AGENT_DIR=d,HOME=d,PI_OFFLINE='1'),
                    cwd=d,text=True,capture_output=True,timeout=25)
                self.assertEqual(proc.returncode,0,proc.stderr)
                self.assertIn('OAK',proc.stdout)
                data=server.request_json
                self.assertFalse(data.get('tools'))
                self.assertEqual(data.get('reasoning_effort'),'high')
                self.assertEqual(data['model'],'qwen')
                self.assertNotIn('UNRELATED_GUIDANCE',str(data))
                self.assertEqual(data['messages'][0]['content'],w.PROMPT)

    def test_offline_search(self):
        tools=w.ROOT/'installers/pi-tools'
        self.assertIn('README.md',subprocess.check_output([tools/'fd','--max-depth','1','README'],cwd=w.ROOT,text=True))
        self.assertIn('InfoArk',subprocess.check_output([tools/'rg','InfoArk','README.md'],cwd=w.ROOT,text=True))

    def test_agent(self):
        args=w.pi('oss',True)
        self.assertIn('--offline',args)
        self.assertIn('--tools',args)
        self.assertNotIn('--no-tools',args)

    def test_hash_rejects_equal_size_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test'
            p.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                check(p,dict(size=3,sha256='0'*64))

    def test_manifest(self):
        self.assertEqual(set(w.MODELS),{'qwen','muse','oss'})
        for d in w.MODELS.values():
            self.assertEqual(len(d['revision']),40)
            self.assertIn('tokenizer.json',d['files'])
            self.assertIn('chat_template.jinja',d['files'])
            self.assertTrue(any(k.endswith('.safetensors') for k in d['files']))

    def test_launcher(self):
        self.assertIn('127.0.0.1',subprocess.check_output([w.ROOT/'bin/info-ark','help'],cwd='/',text=True))
