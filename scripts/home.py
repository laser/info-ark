"""Loopback control panel. Only explicit installation requests may fetch data."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess as sp
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler

sys.path.insert(0,str(Path(__file__).resolve().parent))
import packs
from offline_library import LocalServer
from packs import ROOT, MLX, installed

HOST = '127.0.0.1'
PORT = 18740
URL = f'http://{HOST}:{PORT}'
PORTS = dict(ai=18741, library=18742, wiki=18743)
SESSION = ROOT/'cache/home-session'
WEB = ROOT/'config/home'
PY = sys.executable
CLI = ROOT/'bin/info-ark'
if MLX:
    import workstation


def reachable(key):
    try:
        with socket.create_connection((HOST,PORTS[key]),timeout=.3):
            return True
    except OSError:
        return False


def local_command(*args):
    if sys.platform=='darwin':
        return ['/usr/bin/sandbox-exec','-f',ROOT/'config/offline.sb',*args]
    return args


class Manager:
    def __init__(self, downloads):
        self.downloads=downloads
        self.children={}
        self.lock=threading.Lock()
        self.job=None
        self.last=''
        self.started_mlx=False
        self.token=secrets.token_urlsafe(32)

    def running(self,key):
        if key=='ai' and MLX:
            return bool(workstation.process())
        child=self.children.get(key)
        return child is not None and child.poll() is None

    def status(self):
        with self.lock:
            if self.job and self.job[1].poll() is not None:
                key,child=self.job
                self.last=(f'{packs.NAMES[key][0]} installed' if child.returncode==0
                           else f'Installation failed. See logs/install-{key}.log and retry.')
                self.job=None
            services={k:('running' if reachable(k) else 'starting') if self.running(k)
                      else ('occupied' if reachable(k) else 'stopped') for k in PORTS}
            return dict(services=services,downloads=self.downloads,token=self.token,
                        pdfs=sum(1 for folder in ("manuals","reference") for _ in (packs.LIB/folder).glob("*.pdf")),
                        backend='oMLX' if MLX else 'llama.cpp',
                        free=round(shutil.disk_usage(ROOT).free/2**30,1),
                        job=self.job[0] if self.job else None,message=self.last,
                        packs={k:dict(name=n,size=round(size,1),installed=installed(k),
                                      model=k in packs.MODELS or k=='qwen')
                               for k,(n,size) in packs.NAMES.items()})

    def spawn(self,key,cmd):
        with (ROOT/'logs'/f'{key}.log').open('ab') as log:
            return sp.Popen(cmd,cwd=ROOT,stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT,
                            start_new_session=True)

    def start(self,key):
        if self.running(key):
            return
        if reachable(key):
            raise ValueError(f'Port {PORTS[key]} is in use. Stop the other service first.')
        if key=='ai':
            if not any(installed(k) for k in packs.MODELS or ['qwen']):
                raise ValueError('Install a model first.')
            if MLX:
                self.started_mlx=True
                sp.run([CLI,'start'],check=True)
                return
            cmd=[packs.LLAMA,'-m',packs.GGUF,'--host',HOST,'--port','18741',
                 '--alias','qwen','-c','16384','--parallel','1','--temp','0.1','--offline','--no-webui']
        elif key=='wiki':
            if not installed('wiki'):
                raise ValueError('Install Wikipedia first.')
            cmd=[packs.KIWIX,'-i',HOST,'-p','18743','-b',packs.ZIM]
        else:
            cmd=[PY,'-IB',ROOT/'scripts/home.py','--reader']
        child=self.spawn(key,local_command(*cmd) if self.downloads else cmd)
        self.children[key]=child
        for _ in range(300):
            if child.poll() is not None:
                raise ValueError(f'Could not start {key}. See logs/{key}.log.')
            if reachable(key):
                if key!='ai':
                    return
                try:
                    with urllib.request.urlopen('http://127.0.0.1:18741/health', timeout=1) as response:
                        if response.status==200:
                            return
                except OSError:
                    pass
            time.sleep(.1)
        self.stop(key)
        raise ValueError(f'{key} timed out. See logs/{key}.log.')

    def stop(self,key):
        if key=='ai' and MLX:
            sp.run([CLI,'stop'],check=True)
            self.started_mlx=False
        elif self.running(key):
            child=self.children[key]
            child.terminate()
            try:
                child.wait(timeout=12)
            except sp.TimeoutExpired:
                child.kill()
                child.wait()

    def action(self,verb,key):
        with self.lock:
            if verb=='install' and self.downloads and key in packs.NAMES:
                if key=='addresses' and not installed('maps'):
                    raise ValueError('Install Western US maps before adding addresses.')
                if self.job or installed(key):
                    raise ValueError('Already installed or another download is active.')
                if key in packs.MODELS and self.running('ai'):
                    raise ValueError('Stop AI before installing a model.')
                self.job=(key,self.spawn('install-'+key,[PY,'-IB','scripts/packs.py',key]))
                self.last=''
            elif verb=='start' and key=='ai' and self.job and self.job[0] in packs.MODELS:
                raise ValueError('Wait for the model installation to finish.')
            elif verb in ('start','stop') and key in PORTS:
                (self.start if verb=='start' else self.stop)(key)
            else:
                raise ValueError('Action unavailable.')

    def close(self):
        with self.lock:
            if self.job and self.job[1].poll() is None:
                os.killpg(self.job[1].pid,signal.SIGTERM)
                self.job[1].wait()
            for key in list(self.children):
                self.stop(key)
            if self.started_mlx:
                self.stop('ai')

    def chat(self,data):
        model=data.get('model')
        messages=data.get('messages')
        if (not self.running('ai') or model not in (packs.MODELS or ['qwen']) or not installed(model)
                or not isinstance(messages,list) or not messages or len(messages)>24
                or any(not isinstance(m,dict) or set(m)!={'role','content'} or
                       m['role'] not in ('user','assistant') or not isinstance(m['content'],str)
                       for m in messages)):
            raise ValueError('Start AI and choose an installed model.')
        payload=dict(model=model,messages=messages,max_tokens=2048,stream=False)
        request=urllib.request.Request('http://127.0.0.1:18741/v1/chat/completions',
            json.dumps(payload).encode(),{'Content-Type':'application/json'})
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request,timeout=600) as response:
            message=json.load(response)['choices'][0]['message']
            return dict(answer=message.get('content') or 'No answer returned. Try a shorter question.')


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,data,code=200,mime='application/json'):
        body=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host')!=f'{HOST}:{PORT}':
            return self.reply({},403)
        if self.path=='/status':
            return self.reply(self.server.manager.status())
        assets={'/':('index.html','text/html; charset=utf-8'),'/home.css':('home.css','text/css'),
                '/home.js':('home.js','text/javascript'),'/ridge.svg':('ridge.svg','image/svg+xml')}
        if self.path not in assets:
            return self.reply({},404)
        file,mime=assets[self.path]
        self.reply((WEB/file).read_bytes(),mime=mime)

    def do_POST(self):
        manager=self.server.manager
        if (self.headers.get('Host')!=f'{HOST}:{PORT}' or self.headers.get('Origin')!=URL
                or self.headers.get('X-Home-Token')!=manager.token
                or self.headers.get_content_type()!='application/json'):
            return self.reply({},403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=65536:
                raise ValueError('Request too large. Start a new conversation.')
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):
                raise ValueError('Invalid request')
            if self.path=='/chat':
                return self.reply(manager.chat(data))
            if self.path!='/action':
                return self.reply({},404)
            manager.action(data.get('action'),data.get('key'))
            self.reply(manager.status())
        except (ValueError,TypeError,KeyError,IndexError,OSError,sp.SubprocessError) as exc:
            self.reply(dict(error=str(exc)),400)


def main():
    parser=argparse.ArgumentParser(prog='info-ark up',description='InfoArk home',allow_abbrev=False)
    parser.add_argument('--downloads',action='store_true',help='enable manual online installations')
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--reader',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.reader:
        import offline_library
        return offline_library.serve(with_wiki=False)
    with LocalServer((HOST,PORT),Handler) as server:
        manager=server.manager=Manager(args.downloads)
        SESSION.write_text(manager.token)
        signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
        try:
            manager.start('library')
        except ValueError as exc:
            print(exc)
        print(f'InfoArk  {URL}/   •   Ctrl+C to stop',flush=True)
        try:
            if not args.no_browser:
                threading.Thread(target=webbrowser.open,args=(URL+'/',),daemon=True).start()
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            SESSION.unlink(missing_ok=True)
            manager.close()


if __name__=='__main__':
    main()
