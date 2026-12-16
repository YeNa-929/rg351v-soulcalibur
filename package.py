"""Build QWER TUBE from Git HEAD and the release's runtime ZIP (no private data)."""
import hashlib, json, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath

VERSION = '2.1.1'
ROOT = Path(__file__).resolve().parent
REPO = 'YeNa-929/rg351v-youtube'
RUNTIME = 'QWER-TUBE-runtime-v2.1.1.zip'
OUT = 'RG351V-QWER-TUBE-v2.1.1.zip'

def git(*args): return subprocess.check_output(['git','-C',str(ROOT),*args])
def digest(data): return hashlib.sha256(data).hexdigest()
def disk_digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def safe(name):
    p=PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name: raise ValueError(name)
def entry(z,name,data,mode):
    safe(name)
    info=zipfile.ZipInfo(name,(2026,12,16,0,0,0)); info.create_system=3
    info.external_attr=(stat.S_IFREG|mode)<<16
    z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
def main():
    output=Path(sys.argv[1] if len(sys.argv)>1 else ROOT/'dist').resolve(); output.mkdir(parents=True,exist_ok=True)
    manifest=json.loads(git('show','HEAD:runtime-manifest.json'))
    runtime=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else output/RUNTIME
    if not runtime.is_file():
        subprocess.run(['gh','release','download','v'+VERSION,'--repo',REPO,'--pattern',RUNTIME,'--dir',str(output)],check=True)
    if not runtime.is_file() or disk_digest(runtime)!=manifest['archive_sha256']: raise RuntimeError('Runtime ZIP checksum mismatch')
    target=output/OUT; seen=set()
    with zipfile.ZipFile(runtime) as r, zipfile.ZipFile(target,'w',allowZip64=True) as z:
        if set(r.namelist())!=set(manifest['files']) or len(r.namelist())!=len(manifest['files']): raise RuntimeError('Runtime file list mismatch')
        records=git('ls-tree','-r','-z','HEAD','pilastube','QWER TUBE.sh','README.md','LICENSE').split(b'\0')
        for rec in records:
            if not rec: continue
            meta,path=rec.split(b'\t',1); mode,kind,obj=meta.decode().split(); name=path.decode('utf-8')
            if kind!='blob' or mode not in ('100644','100755'): raise ValueError(name)
            p=PurePosixPath(name)
            if (p.suffix in ('.json','.pyc','.pyo','.bak','.old') or p.name in ('device.txt','u_preferences.txt') or any(part.startswith('.') or part=='__pycache__' for part in p.parts) or ('logs' in p.parts and p.name!='README.txt')): raise ValueError('Unsafe tracked path '+name)
            dest='pilastube/'+name if name in ('README.md','LICENSE') else name
            if dest in seen or dest in manifest['files']: raise ValueError('Duplicate '+dest)
            data=git('show','HEAD:'+name)
            if name.endswith('.sh') or name=='pilastube/ffmpeg-linux-arm64':
                if b'\r' in data: raise ValueError('CRLF in '+name)
                mode='100755'
            entry(z,dest,data,int(mode,8)&0o777); seen.add(dest)
        for name,rec in sorted(manifest['files'].items()):
            if name in seen: raise ValueError(name)
            data=r.read(name)
            if len(data)!=rec['size'] or digest(data)!=rec['sha256']: raise ValueError('Runtime file mismatch: '+name)
            entry(z,name,data,rec['mode']); seen.add(name)
    required={'QWER TUBE.sh','pilastube/PilasTube.py','pilastube/rockplay.py','pilastube/qwer_resident_engine.py','pilastube/qwer_vision_patch.py','pilastube/qwer-resident.pyz','pilastube/ffmpeg-linux-arm64','pilastube/ffmpeg-linux-arm64.qwer-original','pilastube/node','pilastube/node.LICENSE','pilastube/yt-dlp','pilastube/qjs','pilastube/yt-fast-runtime/yt-dlp_linux_aarch64','pilastube/yt-fast-runtime/qwer-node'}
    with zipfile.ZipFile(target) as z:
        if not required.issubset(z.namelist()) or z.testzip() is not None: raise RuntimeError('Install ZIP verification failed')
        for name in ('pilastube/node','pilastube/qjs','pilastube/ffmpeg-linux-arm64.qwer-original','pilastube/yt-fast-runtime/yt-dlp_linux_aarch64'):
            with z.open(name) as f: b=f.read(20)
            if b[:5]!=b'\x7fELF\x02' or b[18:20]!=bytes([183,0]): raise ValueError('Not AArch64 ELF: '+name)
        if len(z.read('pilastube/gen.bgra'))!=90*60*4 or len(z.read('pilastube/wige.bgra'))!=60*60*4: raise ValueError('Theme icon dimensions')
        if not z.read('pilastube/ffmpeg-linux-arm64').startswith(b'#!/bin/sh'): raise ValueError('Missing FFmpeg wrapper')
        if z.read('pilastube/yt-fast-runtime/qwer-node') != b'#!/bin/sh\nexec "$(dirname "$0")/../node" "$@"\n' or not ((z.getinfo('pilastube/yt-fast-runtime/qwer-node').external_attr >> 16) & 0o111): raise ValueError('Invalid runtime wrapper: '+'pilastube/yt-fast-runtime/qwer-node')
        if z.read('pilastube/yt-dlp') != b'#!/bin/sh\nexec "$(dirname "$0")/yt-fast-runtime/yt-dlp_linux_aarch64" "$@"\n' or not ((z.getinfo('pilastube/yt-dlp').external_attr >> 16) & 0o111): raise ValueError('Invalid runtime wrapper: '+'pilastube/yt-dlp')
        print(len(z.namelist()),'files verified')
    for asset in (target,runtime):
        (output/(asset.name+'.sha256')).write_text(disk_digest(asset)+'  '+asset.name+'\n',encoding='ascii')
    print(target)
if __name__=='__main__': main()
