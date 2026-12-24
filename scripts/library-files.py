import sys,json,subprocess,hashlib,concurrent.futures
from pathlib import Path

# Verify executable web assets before serving them from the local reader.
checksums = {path:sha for sha,path in (line.split('  ',1) for line in
             Path('manifests/library.sha256').read_text().splitlines()) if path.startswith('library/tools/')}

def download(item):
    name,url=item
    p=Path('library')/name
    if p.suffix.lower() in {'.pdf','.epub'}:
        raise ValueError('Add personal documents locally')
    if p.exists():return
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix(p.suffix+'.part')
    subprocess.run(['curl','-fsSL','--retry','3','--max-time','240','-o',tmp,url],check=True)
    with tmp.open('rb') as f:
        if name.startswith('tools/') and hashlib.file_digest(f,'sha256').hexdigest()!=checksums.get(str(p)):
            raise ValueError(name)
    tmp.rename(p)
    print(name,flush=True)
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        files=json.load(sys.stdin) if len(sys.argv)>1 else json.loads(Path('config/library-files.json').read_text())
        list(pool.map(download,files.items()))
