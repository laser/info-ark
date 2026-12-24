"""Download the complete indexes and entry bodies of selected DevDocs sets."""
import concurrent.futures,json,subprocess
from pathlib import Path

root=Path('library/programming')
root.mkdir(parents=True,exist_ok=True)
def get(slug):
    folder=root/slug
    folder.mkdir(exist_ok=True)
    for name in ['index.json','db.json']:
        p=folder/name
        if not p.is_file():
            tmp=p.with_suffix('.part')
            subprocess.run(['curl','--retry','5','-fsSL','https://documents.devdocs.io/'+slug+'/'+name,'-o',tmp],check=True)
            json.loads(tmp.read_bytes())
            tmp.rename(p)
    print(slug,len(json.loads((folder/'db.json').read_bytes())),flush=True)

if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(get,'python~3.12 javascript bash git node~24_lts npm gnu_make sqlite css html typescript'.split()))
