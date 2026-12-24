"""Shared local inventory and explicit, resumable online installation."""
import argparse
import fcntl
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import pi_runtime

LIB = ROOT/'library'
MLX = (ROOT/'.venv/bin/omlx').is_file()
ARCH = (platform.system(), platform.machine())
BUILDS = {
    ('Darwin','arm64'): ('macos-arm64','d144adfb2f1e3d5854db659e43c958ee292e79e365831a5c3493d51d09a3d126',
                         'macos-arm64','5c64d43176627e558a117146b02ea36b7da2b0cd3a332cbff075cde05d9585f9'),
    ('Linux','x86_64'): ('ubuntu-x64','1e44d9ab20296f5b1c0cd0daa7afae60a5bb2532714c21445812914e0ddb4852',
                         'linux-x86_64','b0ae98dd344aa0469a15ab42feff6d5aafb79541a82fb4e2647c74b073123815'),
    ('Linux','aarch64'): ('ubuntu-arm64','17de89efdf423411baf57ece4661eb9ee63e19fedb120f213608f86a2388bf8a',
                          'linux-aarch64','a9898fc5363437327350db669bbc03dcc7ecfd498dae727d7184bebe77019514'),
}
LLAMA = ROOT/'installers/llama-b13698/llama-server'
GGUF = ROOT/'models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
ZIM = LIB/'wikipedia/wikipedia_en_all_maxi_2026-08.zim'
KIWIX = LIB/'tools'/('kiwix-tools_'+BUILDS[ARCH][2]+'-3.8.2' if ARCH in BUILDS else 'unsupported')/'kiwix-serve'
FILES = json.loads((ROOT/'config/library-files.json').read_text())
STATES = ['california','arizona','oregon','nevada']
MODELS = json.loads((ROOT/'manifests/models.json').read_text()) if MLX else {}
NAMES = {k:(m['repo'].split('/')[-1], sum(f['size'] for f in m['files'].values())/2**30) for k,m in MODELS.items()}
if not MLX:
    NAMES['qwen'] = ('Qwen 3 · 4B', 2.4)
NAMES.update(pi=(f'Pi terminal · {pi_runtime.VERSION}',0.3), docs=('Programming docs',0.2),
             maps=('Western US maps',1.6),
             addresses=('California addresses',1.4), wiki=('English Wikipedia',119))
PROFILES = dict(home=[], minimal=['qwen','pi'], standard=['qwen','pi','docs'], complete=list(NAMES))
if MLX:
    PROFILES['mlx']=[*MODELS,'pi','docs']


def files_for(key):
    return {k:v for k,v in FILES.items() if
            (key=='maps' and k.startswith('tools/') and 'kiwix' not in k) or
            k.startswith(('programming' if key=='docs' else key)+'/')}


def installed(key):
    if key=='pi':
        return pi_runtime.installed()
    if key in MODELS:
        return all((p:=ROOT/'models'/key/name).is_file() and p.stat().st_size==meta['size']
                   for name,meta in MODELS[key]['files'].items())
    if key=='qwen':
        return LLAMA.is_file() and GGUF.is_file() and GGUF.stat().st_size==2497281120
    if key=='wiki':
        return ZIM.is_file() and ZIM.stat().st_size==127418087648 and os.access(KIWIX,os.X_OK)
    if key=='addresses':
        return all((LIB/'maps/ca'/kind/'counts.json').exists() for kind in ('points','ranges'))
    if not all((LIB/k).is_file() for k in files_for(key)):
        return False
    if key=='maps':
        return all((LIB/f'maps/{s}-shortbread-1.0.{ext}').is_file() for s in STATES for ext in ('json','mbtiles'))
    if key=='docs':
        return all((LIB/'programming'/slug/name).is_file() for slug in
                   'python~3.12 javascript bash git node~24_lts npm gnu_make sqlite css html typescript'.split()
                   for name in ('index.json','db.json'))
    return True


def run(*args, **kwargs):
    subprocess.run(args,check=True,cwd=ROOT,**kwargs)


def fetch(url, path, sha):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp = path if path.exists() else path.with_name(path.name+'.part')
    if tmp!=path:
        run('curl','-fSL','--retry','4','-C','-','-o',tmp,url)
    with tmp.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha:
            if tmp!=path:
                tmp.unlink()
            raise ValueError(f'Checksum mismatch for {path.name}')
    if tmp!=path:
        tmp.replace(path)


def builder(key):
    packages = {'maps':['mapbox-vector-tile'], 'addresses':['duckdb','numpy']}[key]
    pins = [line for line in (ROOT/'manifests/library-build.lock').read_text().splitlines()
            if line.split('==')[0] in packages]
    dest = ROOT/'cache/lib/py'
    uv = ROOT/'cache/bootstrap/bin/uv'
    if uv.exists():
        run(uv,'pip','install','--target',dest,*pins)
    else:
        run(sys.executable,'-Im','pip','install','--target',dest,*pins)
    return dict(os.environ,PYTHONPATH=str(dest))


def install(key):
    if installed(key):
        print('Already installed',key,flush=True)
        return
    print('Installing',key,flush=True)
    if key=='pi':
        pi_runtime.install(ARCH,fetch)
    elif key in MODELS:
        run(sys.executable,'-IB','scripts/download.py',key)
    elif key=='qwen':
        arch,sha,*_ = BUILDS[ARCH]
        archive = ROOT/f'installers/llama-b13698-bin-{arch}.tar.gz'
        fetch('https://github.com/ggml-org/llama.cpp/releases/download/b13698/'+archive.name,archive,sha)
        run('tar','-xzf',archive,'-C',ROOT/'installers')
        run(LLAMA,'--version')
        fetch('https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/'+GGUF.name,
              GGUF,'3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597')
    elif key=='wiki':
        archive = Path(str(KIWIX.parent)+'.tar.gz')
        fetch('https://download.kiwix.org/release/kiwix-tools/'+archive.name,archive,BUILDS[ARCH][3])
        run('tar','-xzf',archive,'-C',LIB/'tools')
        run(KIWIX,'--version')
        run(sys.executable,'-IB','scripts/wikipedia.py')
    elif key=='addresses':
        (LIB/'maps/ca').mkdir(parents=True,exist_ok=True)
        run('bash','scripts/ca-addresses',env=builder(key))
    else:
        run(sys.executable,'-IB','scripts/library-files.py','--selected',input=json.dumps(files_for(key)),text=True)
        if key=='docs':
            run(sys.executable,'-IB','scripts/devdocs.py')
        if key=='maps':
            (LIB/'maps').mkdir(exist_ok=True)
            run('bash','scripts/maps-download','tiles')
            env=builder(key)
            for state in STATES:
                run(sys.executable,'-B','scripts/library-index.py',state,env=env)
    if not installed(key):
        raise RuntimeError(f'Incomplete installation of {key}')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('selection',choices=[*PROFILES,*NAMES])
    selection=parser.parse_args().selection
    if ARCH not in BUILDS:
        parser.error('Supported builds: Apple Silicon or Linux x86_64/aarch64')
    with (ROOT/'cache/install.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        keys=PROFILES.get(selection,[selection])
        needed=sum(NAMES[k][1] for k in keys if not installed(k))
        print(f'{ARCH} • estimated new content {needed:.1f} GiB before temporary files',flush=True)
        if needed and shutil.disk_usage(ROOT).free/2**30 < needed+2:
            parser.error('Insufficient disk space')
        for key in keys:
            install(key)


if __name__=='__main__':
    main()
