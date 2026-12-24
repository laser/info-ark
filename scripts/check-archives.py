"""Verify each Git bundle as a complete standalone archive, plus tar file readability."""
import subprocess,tarfile,tempfile,json
from pathlib import Path
root=Path('library/sources')
revisions={}
with tempfile.TemporaryDirectory(dir='cache') as tmp:
    subprocess.run(['git','init','--bare','-q',tmp],check=True)
    for bundle in sorted((root/'git').glob('*.bundle')):
        subprocess.run(['git','bundle','verify',bundle.resolve()],check=True,cwd=tmp,stdout=subprocess.DEVNULL)
        if bundle.stem!='info-ark':
            revisions[bundle.stem]=subprocess.check_output(['git','bundle','list-heads',bundle],text=True).split()[0]
for archive in [*root.glob('npm/*.tgz'),*root.glob('python/*.tar.*'),*root.glob('runtime/*.tar.*')]:
    with tarfile.open(archive) as tf:
        if not tf.getmembers():raise ValueError(archive)
print('Source archives readable')
out=Path('manifests/source-revisions.json')
if out.exists() and json.loads(out.read_text())!=revisions:raise ValueError('Git revision mismatch')
out.write_text(json.dumps(revisions,indent=2)+'\n')
