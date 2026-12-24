import fcntl
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess as sp
import sys
import time
import urllib.request
import urllib.error

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
CACHE = ROOT/'cache'
STATE = CACHE/'server.json'
PI = CACHE/'pi'
CONF = ROOT/'config'
LOG = ROOT/'logs/server.log'
MODELS = json.loads((ROOT/'manifests/models.json').read_text())
SETTINGS = json.loads((CONF/'omlx/settings.json').read_text())
PORT = SETTINGS['server']['port']
BASE = f'http://127.0.0.1:{PORT}'
PROMPT = (CONF/'pi/chat.txt').read_text().strip()
HELP = """info-ark up [--downloads]        Open the local home screen
info-ark [qwen|muse|oss] [prompt]   Private chat, no tools (default qwen)
info-ark agent [qwen|muse|oss]      Pi with local file and shell tools
info-ark start | stop | status | models | doctor | benchmark | help
info-ark library                  Browse offline maps, references and Wikipedia
  Library    http://127.0.0.1:18742/
  Maps       http://127.0.0.1:18742/#map
  Wikipedia  http://127.0.0.1:18743/
AI model list (JSON) """ + BASE + '/v1/models'


def api(path='/v1/models', data=None, timeout=600, stream=False):
    req = urllib.request.Request(BASE+path, None if data is None else json.dumps(data).encode(),
                                 {'Content-Type':'application/json'})
    try:
        response = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=timeout)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'{exc.code} {exc.read().decode()[:700]}') from exc
    if stream:
        return response
    with response:
        return json.load(response)


def process():
    if STATE.exists():
        info = json.loads(STATE.read_text())
        try:
            p = psutil.Process(info['pid'])
            if (p.create_time()==info['created'] and p.status()!=psutil.STATUS_ZOMBIE
                    and Path(p.exe()).resolve()==Path(sys.executable).resolve()):
                return p
        except psutil.NoSuchProcess:
            pass
    return None


def complete(alias):
    for name, meta in MODELS[alias]['files'].items():
        path = ROOT/'models'/alias/name
        if not path.is_file() or path.stat().st_size != meta['size']:
            return False
    return True


def configure(ids):
    PI.mkdir(parents=True, exist_ok=True)
    provider = json.loads((CONF/'pi/provider.json').read_text())
    provider['baseUrl'] = BASE+'/v1'
    provider['models'] = [
        dict(id=a, name=MODELS[a]['repo'].split('/')[-1],
             contextWindow=32768, maxTokens=8192, reasoning=True,
             input=['text'] if a=='oss' else ['text','image'],
             thinkingLevelMap=dict(off='off' if a=='qwen' else None, minimal=None,
                                   medium=None if a=='qwen' else 'medium',
                                   xhigh=None if a=='oss' else 'xhigh'),
             compat=dict(provider['compat'],supportsReasoningEffort=True,thinkingFormat='openai'))
        for a in MODELS if a in ids and complete(a)]
    (PI/'models.json').write_text(json.dumps({'providers':{'local':provider}},indent=2))
    shutil.copyfile(CONF/'pi/settings.json', PI/'settings.json')


def lock():
    handle = (CACHE/'control.lock').open('a')
    fcntl.flock(handle, fcntl.LOCK_EX)
    return handle


def start(cache_dir=None):
    with lock():
        child = None
        if not process():
            with socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(('127.0.0.1', PORT))
            base = CACHE/'omlx'
            base.mkdir(exist_ok=True)
            shutil.copyfile(CONF/'omlx/settings.json', base/'settings.json')
            config = {a:dict(max_context_window=32768,max_tokens=8192,ttl_seconds=900,is_default=(a=='qwen')) for a in MODELS}
            (base/'model_settings.json').write_text(json.dumps(dict(version=4,models=config)))
            with LOG.open('ab') as log:
                child = sp.Popen([sys.executable,'-I','-B',ROOT/'.venv/bin/omlx','serve',
                                  '--base-path',base,'--model-dir',ROOT/'models',
                                  '--host','127.0.0.1','--port',str(PORT),'--memory-guard-gb','92',
                                  '--max-concurrent-requests','1','--paged-ssd-cache-max-size','4GB',
                                  '--no-hf-cache','--headless',
                                  *(['--paged-ssd-cache-dir',cache_dir] if cache_dir else [])],cwd=ROOT,env=dict(os.environ,HOME=str(CACHE/'home')),stdin=sp.DEVNULL,
                                 stdout=log,stderr=sp.STDOUT,start_new_session=True)
            STATE.write_text(json.dumps(dict(pid=child.pid,created=psutil.Process(child.pid).create_time())))
        for _ in range(240):
            if child and child.poll() is not None:
                break
            try:
                ids = [item['id'] for item in api(timeout=1)['data']]
            except (OSError, RuntimeError):
                time.sleep(.5)
                continue
            configure(ids)
            return ids
        raise RuntimeError(f'Server failed to become ready. See {LOG}')


def stop():
    with lock():
        p = process()
        if p:
            p.terminate()
            p.wait(90)
        STATE.unlink(missing_ok=True)


def pi(alias, agent=False, prompt=None, cwd=None):
    args = [ROOT/'installers/node/node',ROOT/'node_modules/.bin/pi','--offline',
            '--provider','local','--model',alias,'--models','local/*',
            '--no-extensions','--no-skills','--no-prompt-templates','--no-themes','--no-mcp']
    if agent:
        args += ['--tools','read,bash,edit,write,grep,find,ls']
    else:
        args += ['--no-tools','--extension',CONF/'pi/chat.mjs','--no-context-files','--system-prompt',PROMPT,'--no-session']
    if prompt:
        args += ['--print','--no-session','--',prompt]
    return args


def status(doctor=False):
    print(BASE+'/v1', 'server running' if process() else 'stopped')
    loaded = set()
    issues = []
    if process():
        result = api('/v1/models/status',timeout=5)
        loaded = {m['id'] for m in result['models'] if m.get('loaded')}
        print('Models in memory %.2f GiB' % (result['current_model_memory']/2**30))
        print('Server RSS %.2f GiB' % (process().memory_info().rss/2**30))
        if doctor:
            if api('/health',timeout=5).get('default_model')!='qwen':
                issues.append('API default model')
            issues.extend(set(MODELS)-{m['id'] for m in result['models']})
            for m in result['models']:
                if m['id'] in MODELS and (m['max_context_window']!=32768 or m['max_tokens']!=8192):
                    issues.append(m['id']+' limits')
    for a,d in MODELS.items():
        ok = complete(a)
        if not ok:
            issues.append(a)
        print(a,d['repo'],'installed' if ok else 'incomplete','loaded' if a in loaded else '',
              'text' if a=='oss' else 'text + image','32768 context')
    print('Available memory %.1f GiB, free disk %.1f GiB' %
          (psutil.virtual_memory().available/2**30, shutil.disk_usage(ROOT).free/2**30))
    sp.run(['du','-sh',ROOT])
    if doctor:
        for path in ['.venv/bin/omlx','node_modules/.bin/pi','installers/node/node','installers/pi-tools/fd','installers/pi-tools/rg']:
            if not os.access(ROOT/path,os.X_OK):
                issues.append(path)
        from openai_harmony import load_harmony_encoding, HarmonyEncodingName
        load_harmony_encoding(HarmonyEncodingName.HARMONY_GPT_OSS)
        for path in CONF.rglob('*.json'):
            json.loads(path.read_text())
        if SETTINGS['server']['host']!='127.0.0.1' or SETTINGS['model']['model_fallback']:
            issues.append('unsafe server configuration')
        for a,model in MODELS.items():
            if complete(a):
                cfg=json.loads((ROOT/'models'/a/'config.json').read_text())
                if model['architecture'] not in cfg.get('architectures',[]):
                    issues.append(a+' architecture')
        if issues:
            sys.exit('Missing or incomplete: '+', '.join(issues))


def main(args):
    cmd = args[0] if args else 'qwen'
    if cmd in ('help','-h','--help'):
        print(HELP)
    elif cmd in ('library', 'library/'):
        from offline_library import serve
        serve()
    elif cmd=='start':
        print(BASE+'/v1',start())
    elif cmd=='stop':
        stop()
    elif cmd in ('status','doctor','models'):
        status(cmd=='doctor')
    elif cmd=='benchmark':
        from benchmark import run
        if set(args[1:])-set(MODELS):
            sys.exit(HELP)
        run(args[1:])
    else:
        agent = cmd=='agent'
        if agent:
            args = args[1:]
        a = args[0] if args else 'qwen'
        if a not in MODELS:
            sys.exit(HELP)
        if not complete(a):
            sys.exit(f'{a} incomplete. Run make download-models.')
        if a not in start():
            sys.exit(f'{a} unavailable. Restart after downloads.')
        print('AGENT — local shell and file tools enabled' if agent else 'CHAT — tools disabled',a,file=sys.stderr)
        command = pi(a,agent,' '.join(args[1:]))
        if not agent:
            os.chdir(PI)
        os.execv(command[0],command)


if __name__=='__main__':
    try:
        main(sys.argv[1:])
    except (OSError, RuntimeError, psutil.Error) as e:
        sys.exit(str(e))
