"""Resume a Kiwix Metalink download, verifying pieces before writing them."""
import concurrent.futures, hashlib, os, subprocess, time, xml.etree.ElementTree as ET
from pathlib import Path

name='wikipedia_en_all_maxi_2026-08.zim'
target=Path('library/wikipedia')/name
xml=Path('library/wikipedia')/(name+'.meta4')
target.parent.mkdir(exist_ok=True,parents=True)
if not xml.exists():
    subprocess.run(['curl','-fsSL','--retry','4','https://download.kiwix.org/zim/wikipedia/'+name+'.meta4','-o',xml],check=True)
file=ET.parse(xml).find('{*}file')
size=int(file.findtext('{*}size'))
expected='34162d18b9f96f494eac48a73a309c72e0bc95d85f76be405d0f5de795854aa6'
pieces=file.find('{*}pieces')
block=int(pieces.attrib['length'])
urls=[n.text for n in file.findall('{*}url') if n.text.startswith('https://')]
preferred=[u for u in urls if any(h in u for h in ('dumps.wikimedia.org','ftpmirror.your.org','ny.mirror.driftle.ss'))]
urls=preferred or urls
part=target.with_suffix('.zim.part')
def valid(data,i):
    return hashlib.sha1(data).hexdigest()==pieces[i].text
def fetch(i):
    end=min(i+32,len(pieces))
    start=i*block
    stop=min(end*block,size)
    if os.fstat(fd).st_size>=stop and all(valid(os.pread(fd,block,j*block),j) for j in range(i,end)):
        return
    for k in range(15):
        url=urls[(i//32+k)%len(urls)]
        r=subprocess.run(['curl','-fsSL','--connect-timeout','10','--speed-time','25','--speed-limit','250000','--max-time','160','--max-filesize',str(stop-start),'-r',f'{start}-{stop-1}',url],capture_output=True)
        if r.returncode or len(r.stdout)!=stop-start:
            print('retry',i,url.split('/')[2],r.stderr[:90],flush=True)
            time.sleep(2)
            continue
        if all(valid(r.stdout[(j-i)*block:(j-i+1)*block],j) for j in range(i,end)):
            if os.pwrite(fd,r.stdout,start)!=stop-start:
                raise IOError('Short write')
            print('ok',i,url.split('/')[2],flush=True)
            return
    raise IOError(i)
if not target.exists():
    with part.open('r+b' if part.exists() else 'w+b') as f:
        fd=f.fileno()
        with concurrent.futures.ThreadPoolExecutor(10) as pool:
            list(pool.map(fetch,range(0,len(pieces),32)))
with (target if target.exists() else part).open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
        raise ValueError('ZIM checksum mismatch')
if not target.exists():
    part.rename(target)
print('Verified',target)
