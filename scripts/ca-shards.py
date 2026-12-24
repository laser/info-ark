"""Partition by street name so the browser reads only local, bounded files."""
import json, re, sys
from functools import lru_cache
from pathlib import Path
import duckdb as db

@lru_cache(maxsize=300000)
def bucket(street):
    key = re.sub('[^a-z0-9 ]','',street.lower()).split()
    if not key:return 0
    if len(key)>1 and key[0] in directions:key.pop(0)
    value=0
    for ch in key[0]:
        value=(value*31+ord(ch))%512
    return value

directions='n s e w north south east west ne nw se sw northeast northwest southeast southwest'.split()
kind=sys.argv[1]
folder=Path('library/maps/ca')/kind
folder.mkdir(parents=True, exist_ok=True)
query = {
'ranges':"""select street,lo,hi,zip,parity,x1,y1,x2,y2,code from 'cache/lib/tiger/*.parquet'
 where lo>0 and hi>0 and x1 is not null and y1 is not null and x2 is not null and y2 is not null""",
'points':"""select street,number,zip,city,x,y,code from 'cache/lib/ca-points.parquet'"""}[kind]
db.execute('set threads=5')
cols=[v[0] for v in db.execute('describe '+query).fetchall()]
cursor=db.execute('select street, code, json_array('+','.join(cols)+') from ('+query+')')
files=[(folder/f'{i}.part').open('w') for i in range(512)]
counts={}
seen=set()
while rows:=cursor.fetchmany(50000):
    for street, code, data in rows:
        stream=files[bucket(street)]
        stream.write((',' if stream in seen else '[')+data+'\n')
        seen.add(stream)
        counts[code]=counts.get(code,0)+1
for i,stream in enumerate(files):
    stream.write(']\n' if stream in seen else '[]\n')
    stream.close()
    Path(stream.name).replace(folder/f'{i}.json')
(folder/'counts.json').write_text(json.dumps(counts,sort_keys=True,indent=2)+'\n')
print(kind,len(counts),sum(counts.values()))
