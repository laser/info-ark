"""Snapshot and verify library contents. The moving project bundle is checksummed separately."""
import hashlib,json,sqlite3,sys,zipfile
from pathlib import Path
from contextlib import closing

lib=Path('library')
manifest=Path('manifests/library.sha256')
private=lib/'private-pdfs.sha256'
bundle=lib/'sources/git/info-ark.bundle'
bundle_hash=lib/'sources/project.sha256'
def digest(path,algorithm='sha256'):
    with path.open('rb') as f:return hashlib.file_digest(f,algorithm).hexdigest()
def require(ok,message):
    if not ok:raise SystemExit(str(message))

def validate():
    for file in json.loads(Path('config/library-files.json').read_text()):
        path=lib/file
        require(path.is_file() and path.stat().st_size,path)
    for name in ['tools/kiwix-tools_macos-arm64-3.8.2/kiwix-serve']:
        require((lib/name).is_file(),name)
    for state in ('california','arizona','nevada','oregon'):
        base=lib/'maps'
        pbf=base/(state+'-latest.osm.pbf')
        require(digest(pbf,'md5')==Path(str(pbf)+'.md5').read_text().split()[0],pbf)
        tiles=base/(state+'-shortbread-1.0.mbtiles')
        with closing(sqlite3.connect(tiles.resolve().as_uri()+'?mode=ro',uri=True)) as con:
            require(con.execute('pragma quick_check').fetchone()==('ok',),tiles)
        require(len(json.loads(tiles.with_suffix('.json').read_text()))>500,tiles)
    ca=lib/'maps/ca'
    codes={f'06{i:03d}' for i in range(1,116,2)}
    require(json.loads((ca/'counties.json').read_text()).keys()==codes, 'Missing California county')
    for kind in ('points','ranges'):
        counts=json.loads((ca/kind/'counts.json').read_text())
        require(counts.keys()==codes and min(counts.values())>0, kind)
        require(all((ca/kind/f'{i}.json').is_file() for i in range(512)), kind)
    for name in 'python~3.12 javascript bash git node~24_lts npm gnu_make sqlite css html typescript'.split():
        d=lib/'programming'/name
        entries=json.loads((d/'index.json').read_bytes())['entries']
        db=json.loads((d/'db.json').read_bytes())
        require('index' in db and all(e['path'].split('#')[0] in db for e in entries),d)
    with zipfile.ZipFile(lib/'programming/python-3.12-docs-html.zip') as z:
        require(z.testzip() is None,'Corrupt Python ZIP')
    for repo in 'info-ark pi omlx mlx mlx-lm mlx-vlm mlx-embeddings mlx-audio kiwix-tools maplibre-gl-js'.split():
        require((lib/'sources/git'/(repo+'.bundle')).is_file(),repo)
    require(len(list((lib/'sources/python').glob('*')))>=99,'Incomplete Python sources')
    require(len(list((lib/'sources/npm').glob('*.tgz')))>=121,'Incomplete npm archives')
    require((lib/'wikipedia/wikipedia_en_all_maxi_2026-08.zim').stat().st_size==127418087648,'Missing Wikipedia')

if __name__=='__main__':
    validate()
    if sys.argv[1:]==['record']:
        require(not list(lib.rglob('*.part')),'Finish interrupted downloads first')
        files=sorted(p for p in lib.rglob('*') if p.is_file() and p not in {bundle,bundle_hash,private} and p.name!='.DS_Store' and p.suffix.lower()!='.pdf')
        entries=[]
        for p in files:
            sha=digest(p)
            if p.suffix=='.zim':require(sha=='34162d18b9f96f494eac48a73a309c72e0bc95d85f76be405d0f5de795854aa6',p)
            entries.append(f'{sha}  {p}\n')
        private.write_text(''.join(f'{digest(p)}  {p}\n' for p in sorted(lib.rglob('*.pdf'))))
        manifest.write_text(''.join(entries))
        bundle_hash.write_text(f'{digest(bundle)}  {bundle}\n')
    else:
        for record in [manifest,bundle_hash]+([private] if private.exists() else []):
            for line in record.read_text().splitlines():
                expected,path=line.split('  ',1)
                require(digest(Path(path))==expected,'Checksum failure: '+path)
    print('Library files verified')
