from pathlib import Path
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys

roots=['.venv/lib','cache/python','installers/node','installers/pi-tools','installers/encodings','node_modules']
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def runtime():
    for root in roots:
        for p in sorted(Path(root).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and p.name!='.DS_Store':
                yield f'{digest(p)}  {p}\n'
    for name in ['.venv/bin/omlx','package-lock.json','manifests/requirements.lock']:
        yield f'{digest(Path(name))}  {name}\n'

if __name__=='__main__':
    record=Path('manifests/runtime.sha256')
    if sys.argv[1:] == ['record']:
        versions={p.name:p.version for p in importlib.metadata.distributions()}
        data={'python':platform.python_version(),'machine':platform.machine(),'macOS':platform.mac_ver()[0],
              'node':subprocess.check_output(['installers/node/node','-v'],text=True).strip(),
              'pi':json.loads(Path('node_modules/@earendil-works/pi-coding-agent/package.json').read_text())['version'],
              'fd':subprocess.check_output(['installers/pi-tools/fd','--version'],text=True).strip(),
              'ripgrep':subprocess.check_output(['installers/pi-tools/rg','--version'],text=True).splitlines()[0],
              'uv':'0.9.28','npm':(Path('installers/node/npm-version').read_text().strip() if Path('installers/node/npm-version').exists() else subprocess.check_output(['npm','-v'],text=True).strip()),
              'python_packages':dict(sorted(versions.items()))}
        Path('manifests/software.json').write_text(json.dumps(data,indent=2)+'\n')
        record.write_text(''.join(runtime()))
    else:
        for line in record.read_text().splitlines():
            expected,name=line.split('  ',1)
            if digest(Path(name))!=expected:
                sys.exit('Runtime integrity failure: '+name)
        print('Runtime integrity verified')
