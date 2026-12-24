"""Project-local Pi runtime, shared by the MLX and portable installations."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT/'installers/node/node'
CLI = ROOT/'node_modules/.bin/pi'
TOOLS = ROOT/'installers/pi-tools'
CONFIG = ROOT/'config/pi'
PI = ROOT/'cache/pi'
VERSION = json.loads((ROOT/'package.json').read_text())['dependencies']['@earendil-works/pi-coding-agent']
NODE_VERSION = '24.24.0'
# Node SHASUMS256.txt and upstream release asset SHA-256 digests.
BUILDS = {
    ('Darwin','arm64'): (
        'darwin-arm64','aarch64-apple-darwin',
        'a729e07b7a04780eaf657544ab0a6d6c25a64a06f835cbc4caf50d9fe4126e14',
        '81bf98a16d3d7230e4a9123fcede243d71ea31a577113476ed43f1cdf4773162',
        '5a145656d5067144001bfce6648767fd3254599aa736f1ffdb7fb907760b8ca1'),
    ('Linux','x86_64'): (
        'linux-x64','x86_64-unknown-linux-musl',
        'dde10a3a9dc4b3a942ecd0aef322dd9ed3ad869eebe7988cfba8101efd6ea937',
        '7e2d07fa2b8807642aaec67b7e2972a9fbe4db26fcb340a7372392db42b26694',
        '54268ab4643c00a290a29b0086066d64b3f56236dd805ec64629a86f9bd29fd0'),
    ('Linux','aarch64'): (
        'linux-arm64','aarch64-unknown-linux-musl',
        'b6f6681e3560e4d61ffbcd6686e25640624276f4b6b28015647bbeee0fb9a5a8',
        '63ea52cb31586e6d98efa2f06d73d542f16c7d0c4af0f07b579aaf9714cf907a',
        '374f1886be881e8e8683d7107278f7af1b6017fda75eb97de71f5783f42b0110')
}


def installed():
    package = ROOT/'node_modules/@earendil-works/pi-coding-agent/package.json'
    try:
        return (all(os.access(p,os.X_OK) for p in (NODE,TOOLS/'fd',TOOLS/'rg'))
                and CLI.is_file() and json.loads(package.read_text())['version']==VERSION)
    except (OSError,ValueError,KeyError):
        return False


def install(arch, fetch):
    target, triple, node_sha, fd_sha, rg_sha = BUILDS[arch]
    cache = ROOT/'cache'
    dist = f'node-v{NODE_VERSION}-{target}'
    archive = cache/(dist+'.tar.gz')
    fetch(f'https://nodejs.org/dist/v{NODE_VERSION}/{archive.name}', archive, node_sha)
    NODE.parent.mkdir(exist_ok=True,parents=True)
    TOOLS.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        subprocess.run(['tar','-xzf',archive,'-C',tmp],check=True)
        runtime = Path(tmp)/dist
        npm = runtime/'lib/node_modules/npm/bin/npm-cli.js'
        env = dict(os.environ,PATH=str(runtime/'bin')+os.pathsep+os.environ['PATH'],
                   npm_config_cache=str(cache/'npm'),npm_config_update_notifier='false')
        subprocess.run([runtime/'bin/node',npm,'ci','--ignore-scripts','--no-audit','--no-fund'],
                       cwd=ROOT,env=env,check=True)
        (NODE.parent/'npm-version').write_text(json.loads((npm.parents[1]/'package.json').read_text())['version'])
        shutil.copy2(runtime/'bin/node',NODE.with_suffix('.tmp'))
        NODE.with_suffix('.tmp').replace(NODE)
    for binary,base,stem,sha in [
        ('fd','sharkdp/fd/releases/download/v10.5.2','fd-v10.5.2',fd_sha),
        ('rg','BurntSushi/ripgrep/releases/download/16.0.0','ripgrep-16.0.0',rg_sha)]:
        folder = f'{stem}-{triple}'
        archive = cache/(folder+'.tar.gz')
        fetch(f'https://github.com/{base}/{archive.name}',archive,sha)
        tmp = TOOLS/(binary+'.tmp')
        with tarfile.open(archive) as tar, tmp.open('wb') as out:
            shutil.copyfileobj(tar.extractfile(folder+'/'+binary),out)
        tmp.chmod(0o755)
        tmp.replace(TOOLS/binary)
    verify()


def verify():
    for binary in ('fd','rg'):
        subprocess.run([TOOLS/binary,'--version'],check=True)
    subprocess.run([NODE,CLI,'--offline','--version'],cwd=ROOT,check=True,
                   env=dict(os.environ,PI_CODING_AGENT_DIR=str(PI),PI_OFFLINE='1'))


def command(alias, agent=False, prompt=None, cwd=None):
    args = [NODE,CLI,'--offline','--provider','local','--model',alias,'--models','local/*',
            '--no-extensions','--no-skills','--no-prompt-templates','--no-themes','--no-mcp']
    if agent:
        args += ['--tools','read,bash,edit,write,grep,find,ls']
    else:
        args += ['--no-tools','--extension',CONFIG/'chat.mjs','--no-context-files',
                 '--system-prompt',(CONFIG/'chat.txt').read_text().strip(),'--no-session']
    if prompt:
        args += ['--print','--no-session','--',prompt]
    return args
