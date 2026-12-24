"""Run Pi against the local portable server, with or without Home open."""
import http.client
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import home
import packs
import pi_runtime as pi

HELP = """info-ark up [--no-browser] [--downloads]   Open Home (default)
info-ark chat [prompt]                      Pi chat, tools off
info-ark agent [prompt]                     Pi with file and shell tools
info-ark doctor                             Check the local installation
info-ark library                            Open the standalone library"""


def configure(base):
    provider = json.loads((pi.CONFIG/'provider.json').read_text())
    provider.update(baseUrl=base, models=[dict(id='qwen', name=packs.NAMES['qwen'][0],
                    contextWindow=16384, maxTokens=2048, reasoning=False, input=['text'],
                    compat=dict(provider['compat'], supportsReasoningEffort=False))])
    settings = json.loads((pi.CONFIG/'settings.json').read_text())
    settings.update(defaultThinkingLevel='off', compaction=dict(reserveTokens=2048,keepRecentTokens=4096))
    pi.PI.mkdir(parents=True, exist_ok=True)
    for name,value in [('models',dict(providers=dict(local=provider))),('settings',settings)]:
        tmp=pi.PI/f'{name}.{os.getpid()}.tmp'
        tmp.write_text(json.dumps(value,indent=2))
        tmp.replace(pi.PI/f'{name}.json')


def use_home():
    """Only request startup from this checkout's running Home instance."""
    if not home.SESSION.is_file():
        return False
    connection=http.client.HTTPConnection(home.HOST,home.PORT,timeout=60)
    try:
        try:
            connection.request('GET','/status')
        except ConnectionRefusedError:
            return False
        actual=json.load(connection.getresponse())['token']
        if actual!=home.SESSION.read_text():
            return False
        connection.request('POST','/action',json.dumps(dict(action='start',key='ai')),
                           {'Content-Type':'application/json','Origin':home.URL,'X-Home-Token':actual})
        response=connection.getresponse()
        if response.status!=200:
            raise ValueError(json.load(response).get('error','Home could not start AI.'))
        return True
    finally:
        connection.close()


def main(args):
    cmd=args[0] if args else 'help'
    if cmd=='library':
        from offline_library import serve
        return serve()
    if cmd=='doctor':
        for key in packs.NAMES:
            print(key,'installed' if packs.installed(key) else 'absent')
        if pi.installed():
            pi.verify()
        return
    if cmd in ('help','-h','--help'):
        print(HELP)
        return
    if cmd not in ('chat','agent','qwen'):
        sys.exit(HELP)
    if not pi.installed() or not packs.installed('qwen'):
        sys.exit('Install Pi and Qwen from Downloads or run ./install.sh minimal while online.')
    agent=cmd=='agent'
    manager=home.Manager(False)
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(143))
    try:
        if not use_home():
            manager.start('ai')
        configure('http://127.0.0.1:18741/v1')
        print('AGENT — file and shell tools enabled' if agent else 'CHAT — tools disabled',file=sys.stderr)
        command=pi.command('qwen',agent,' '.join(args[1:]))
        return subprocess.run(command,cwd=None if agent else pi.PI).returncode
    finally:
        manager.close()


if __name__=='__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit(130)
