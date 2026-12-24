import concurrent.futures, hashlib, json, shutil, subprocess, sys
from pathlib import Path

models=json.loads(Path('manifests/models.json').read_text())
def check(path, meta):
    if not path.is_file() or path.stat().st_size != meta['size']:
        raise ValueError(f'Missing or wrong size: {path}')
    with path.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    if 'blob' in meta:
        digest=hashlib.sha1(f'blob {meta["size"]}\0'.encode()+path.read_bytes()).hexdigest()
        ok=digest==meta['blob']
    else:
        ok=sha==meta['sha256']
    if not ok:
        raise ValueError(f'Integrity failure: {path}')
    return f'{sha}  {path}\n'

def fetch(item):
    alias,name,meta=item
    path=Path('models',alias,name)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() or 'verify' in sys.argv:
        return check(path,meta)
    model=models[alias]
    url=f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{name}"
    temp=path.with_name(name+'.part')
    if not temp.exists() or temp.stat().st_size!=meta['size']:
        subprocess.run(['curl','-fsSL','--retry','8','--retry-all-errors','--speed-limit','1024','--speed-time','90','-C','-','-o',temp,url],check=True)
    line=check(temp,meta)
    temp.rename(path)
    print('Verified',path,flush=True)
    return line.replace('.part\n','\n')

if __name__=='__main__':
    selected = sys.argv[1:] or list(models)
    if selected == ['verify']:
        selected = list(models)
    if set(selected)-models.keys():
        sys.exit('Unknown model')
    jobs=[(a,n,m) for a,d in models.items() if a in selected for n,m in d['files'].items()]
    needed=sum(m['size'] for a,n,m in jobs if not Path('models',a,n).exists())
    if 'verify' not in sys.argv and needed+80*2**30>shutil.disk_usage('.').free:
        sys.exit('Insufficient space with 80 GiB reserve')
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        report=''.join(pool.map(fetch,jobs))
    target=Path('manifests/models.sha256')
    if target.exists() and report!=''.join(line for line in target.read_text().splitlines(True)
                                            if line.split('  ',1)[1].split('/')[1] in selected):
        sys.exit('Checksum manifest mismatch')
    if not target.exists() and set(selected)==models.keys():
        target.write_text(report)
    print('All model files verified')
