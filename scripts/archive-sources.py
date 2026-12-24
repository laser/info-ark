"""Bundle source repositories and retain exact package distributions."""
import base64,concurrent.futures,hashlib,json,re,subprocess,sys
from pathlib import Path
root=Path('library/sources')
for d in ['git','python','npm','runtime']:
    (root/d).mkdir(parents=True,exist_ok=True)

def run(*args,**kw):
    subprocess.run(args,check=True,**kw)

def bundle(item):
    name,repo,rev=item
    dest=(root/'git'/(name+'.bundle')).absolute()
    if dest.exists():return
    tmp=dest.with_suffix('.part')
    d=Path('cache/lib/git')/name
    d.mkdir(parents=True,exist_ok=True)
    run('git','init','-q','--bare',cwd=d)
    run('git','fetch','-q','--no-tags',repo,rev,cwd=d)
    run('git','update-ref','refs/heads/main','FETCH_HEAD',cwd=d)
    run('git','symbolic-ref','HEAD','refs/heads/main',cwd=d)
    run('git','bundle','create',tmp,'HEAD','refs/heads/main',cwd=d)
    run('git','bundle','verify',tmp,stdout=subprocess.DEVNULL,cwd=d)
    tmp.rename(dest)

def fetch(p,url,kind,digest):
    if not p.exists():
        tmp=p.with_suffix('.part')
        run('curl','-fsSL','--retry','4','--max-time','900',url,'-o',tmp)
    else:tmp=p
    with tmp.open('rb') as f:
        if hashlib.file_digest(f,kind).digest()!=digest:raise ValueError(p)
    if tmp!=p:tmp.rename(p)

def python(item):
    name,ver=item
    if name.lower() in {'mlx-audio','mlx-lm','mlx-embeddings','mlx-vlm','omlx'}:return
    url=f'https://pypi.org/pypi/{name}/{ver}/json'
    meta=json.loads(subprocess.check_output(['curl','-fsSL','--retry','3',url]))
    files=meta['urls']
    sd=[x for x in files if x['packagetype']=='sdist']
    if not sd:
        print('NO SDIST',name,ver,meta['info'].get('project_urls'),flush=True)
        return
    x=sd[0]
    fetch(root/'python'/x['filename'],x['url'],'sha256',bytes.fromhex(x['digests']['sha256']))

def npm(item):
    key,info=item
    if not key or 'resolved' not in info:return
    name=key.replace('/','_')+'-'+info['version']+'.tgz'
    kind,h=info['integrity'].split('-',1)
    fetch(root/'npm'/name,info['resolved'],kind,base64.b64decode(h))

def project():
    p=root/'git/info-ark.bundle'
    run('git','bundle','create',p.with_suffix('.tmp'),'HEAD','refs/heads/main')
    run('git','bundle','verify',p.with_suffix('.tmp'))
    p.with_suffix('.tmp').replace(p)
    with p.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    (root/'project.sha256').write_text(f'{sha}  {p}\n')

if __name__=='__main__':
    project()
    if '--project' in sys.argv:sys.exit(0)
    repos=[(r.split('/')[1],'https://github.com/'+r+'.git','refs/tags/'+tag) for r,tag in [
        ('earendil-works/pi','v1.11.0'),('jundot/omlx','v0.8.8'),('ml-explore/mlx','v0.32.5'),
        ('kiwix/kiwix-tools','3.8.2'),('maplibre/maplibre-gl-js','v5.15.0')]]
    repos+=re.findall(r'^(\S+) @ git\+(https://[^@]+)@([a-f0-9]+)$',Path('manifests/requirements.lock').read_text(),re.M)
    versions=json.loads(Path('manifests/software.json').read_text())
    jobs=[(python,versions['python_packages'].items()),(npm,json.loads(Path('package-lock.json').read_text())['packages'].items()),(bundle,repos)]
    errors=[]
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        tasks={pool.submit(fn,x):x[0] for fn,items in jobs for x in items}
        for task in concurrent.futures.as_completed(tasks):
            if task.exception():
                errors.append(tasks[task])
                print('FAILED',tasks[task],task.exception(),flush=True)
    if errors:sys.exit(str(errors))
