#!/usr/bin/env python3
"""QWER TUBE: guarded visionOS VOD direct-format trial and conditional FAST-path patch."""
import ast
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

APP = Path('/storage/roms/ports/pilastube')
TARGET = APP / 'PilasTube.py'
BACKUP = APP / 'PilasTube.py.qwer-vision-before'
HELPER = APP / 'qwer_vision_patch.py'
FAST = APP / 'yt-fast-runtime' / 'yt-dlp_linux_aarch64'
NODE = APP / 'yt-fast-runtime' / 'qwer-node'
MARK = '# QWER_VISION_FAST_V1'
URL = 'https://www.youtube.com/watch?v=1dzoJvvjrm8'
BASELINE = 45.40  # fastest baseline supplied by user
LIMIT = 24.0
_cooldown = 0.0


def skip_args(args):
    """Use visionOS only for default, anonymous requests; retain other extractor options."""
    out = list(args)
    if any(x.split('=',1)[0] in ('--cookies','--cookies-from-browser','--username','--password','-u','-p','--netrc','-n','--netrc-location','--netrc-cmd') for x in out):
        return None
    entries = []
    for i, a in enumerate(out):
        if a == '--extractor-args':
            if i+1 == len(out): return None
            value = out[i+1]
            if value.lower().startswith('youtube:'):
                entries.append((i+1, '', value))
        elif a.startswith('--extractor-args='):
            value = a.split('=', 1)[1]
            if value.lower().startswith('youtube:'):
                entries.append((i, '--extractor-args=', value))
    if len(entries) > 1: return None
    if not entries:
        return out[:-1] + ['--extractor-args', 'youtube:player_client=visionos;skip=hls'] + out[-1:]
    i, prefix, value = entries[0]
    parts = value.split(':', 1)[1].split(';')
    keys = [p.split('=',1)[0].strip().lower().replace('-','_') for p in parts]
    if 'player_client' in keys:
        if keys.count('player_client') != 1: return None
        j = keys.index('player_client')
        if parts[j].partition('=')[2] != 'default': return None
        parts[j] = 'player_client=visionos'
    else:
        parts.append('player_client=visionos')
    if 'skip' in keys:
        if keys.count('skip') != 1: return None
        j = keys.index('skip')
        if '=' not in parts[j]: return None
        vals = parts[j].split('=',1)[1].split(',')
        parts[j] = 'skip=' + ','.join(dict.fromkeys([v for v in vals if v] + ['hls']))
    else:
        parts.append('skip=hls')
    out[i] = prefix + 'youtube:' + ';'.join(p for p in parts if p)
    return out


def direct(f):
    if not isinstance(f, dict) or f.get('protocol') not in ('http','https'): return False
    try:
        p = urlsplit(f.get('url') or '')
        return p.scheme in ('http','https') and bool(p.hostname)
    except ValueError: return False


def vcodec(f): return str(f.get('vcodec') or 'none') != 'none'
def acodec(f): return str(f.get('acodec') or 'none') != 'none'


def info_from(result):
    if result.returncode or not result.stdout or len(result.stdout) > 8*1024*1024:
        return None
    try: info = json.loads(result.stdout.strip())
    except (ValueError, TypeError): return None
    if not isinstance(info,dict): return None
    if info.get('is_live') or info.get('live_status') in ('is_live','is_upcoming','post_live'):
        return None
    if not info.get('duration'): return None
    return info


def pairs(info):
    fs = [f for f in info.get('formats',[]) if direct(f)]
    return [f for f in fs if vcodec(f) and (f.get('height') or 0) >= 360], [f for f in fs if acodec(f)]


def try_fast(app, args, cmd, yx, log):
    global _cooldown
    if time.monotonic() < _cooldown: return None
    if '--dump-single-json' not in args or '--no-playlist' not in args: return None
    if not args: return None
    try:
        url = urlsplit(args[-1])
        if url.scheme != 'https' or url.hostname not in ('www.youtube.com','youtube.com','m.youtube.com') or url.path != '/watch': return None
        if app.prefs.get('proxy','') or app.prefs.get('player_client','Default') != 'Default': return None
        start = cmd.index('--') + 2  # after systemd-run separator and executable
        # Keep executable and guard settings; only append/merge extractor flags.
        trial_args = skip_args(cmd[start:])
        if trial_args is None: return None
        trial = cmd[:start] + trial_args
        trial = ['--property=RuntimeMaxSec=25s' if x == '--property=RuntimeMaxSec=90s' else x for x in trial]
        t = time.monotonic()
        result = subprocess.run(trial, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=35)
        info = info_from(result)
        if info is not None:
            videos,audios = pairs(info)
            if videos and audios:
                quality = getattr(app,'session_quality',None) or app.prefs.get('quality','Auto')
                codec = getattr(app,'session_codec',None) or app.prefs.get('video_codec','Auto')
                v,a,height,note = yx.select_formats(info,quality,codec,audio_lang=app._current_audio_lang())
                vf = [f for f in videos if f.get('url') == v]
                af = [f for f in audios if f.get('url') == a]
                # Do not silently lower an explicitly chosen resolution.
                import re
                q = re.search(r'\d{3,4}',str(quality))
                enough = not q or (height and int(height) >= int(q.group()))
                if vf and enough and (af or (not a and any(acodec(f) for f in vf))):
                    log('VISION_DIRECT metadata seconds=%.2f height=%s' % (time.monotonic()-t,height),'YTDLP')
                    return result
        log('VISION_DIRECT fallback: no compatible direct formats','YTDLP')
    except Exception as e:
        log('VISION_DIRECT fallback: '+type(e).__name__,'YTDLP')
    _cooldown = time.monotonic()+300
    return None


def atomic(path,raw,mode):
    fd,tmp = tempfile.mkstemp(prefix='.qwer-vision-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp,mode); os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def stopped():
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try: args=p.read_bytes().split(b'\0')
        except OSError: continue
        if any(x.endswith(b'/PilasTube.py') or x==b'PilasTube.py' for x in args):
            raise RuntimeError('EXIT_QWER_TUBE_FIRST')


def transform(raw):
    s=raw.decode('utf-8'); lines=s.splitlines(keepends=True)
    if MARK in s: raise RuntimeError('Already installed')
    if '# QWER_FAST_ENGINE_V1' not in s or '# QWER_IPV4_SPEED_V1' in s or '# QWER_MANIFEST_FAST_V1' in s:
        raise RuntimeError('FAST source not as expected; no changes')
    tree=ast.parse(s)
    classes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='PilasTubeApp']
    if len(classes)!=1: raise RuntimeError('Unknown app class')
    candidates=[]
    for fn in classes[0].body:
        if not isinstance(fn,ast.FunctionDef) or fn.name not in ('_run_ytdlp','_qwer_previous_run_ytdlp'): continue
        for branch in fn.body:
            if not isinstance(branch,ast.If): continue
            src=ast.get_source_segment(s,branch) or ''
            if 'yt-fast-runtime' not in src or 'FAST metadata seconds=' not in src: continue
            for n in branch.body:
                if not isinstance(n,ast.Assign) or len(n.targets)!=1 or not isinstance(n.targets[0],ast.Name) or n.targets[0].id!='result': continue
                c=n.value
                if isinstance(c,ast.Call) and isinstance(c.func,ast.Attribute) and c.func.attr=='run' and isinstance(c.func.value,ast.Name) and c.func.value.id=='subprocess' and c.args and isinstance(c.args[0],ast.Name) and c.args[0].id=='cmd': candidates.append(n)
    if len(candidates)!=1 or candidates[0].col_offset!=12: raise RuntimeError('FAST branch not recognized; no changes')
    n=candidates[0]
    insertion='''            # QWER_VISION_FAST_V1
            try:
                from qwer_vision_patch import try_fast as _qwer_vision_fast
                _qwer_vision_result = _qwer_vision_fast(self, args, cmd, YX, LOG)
                if _qwer_vision_result is not None:
                    return _qwer_vision_result
            except Exception as _qwer_vision_error:
                LOG("VISION_DIRECT helper fallback: %s" % type(_qwer_vision_error).__name__, "YTDLP")
'''
    lines[n.lineno-1:n.lineno-1]=[insertion]
    out=''.join(lines).encode('utf-8'); compile(out,str(TARGET),'exec'); return out


def benchmark():
    unit='qwer-vision-test-%d.service'%os.getpid()
    with tempfile.TemporaryDirectory(prefix='qwer-vision-',dir='/tmp') as d:
        cmd=['systemd-run','--quiet','--wait','--pipe','--collect','--unit='+unit,
             '--property=MemoryMax=384M','--property=MemorySwapMax=0','--property=CPUQuota=200%',
             '--property=Nice=5','--property=RuntimeMaxSec=30s','--property=TimeoutStopSec=3s',
             '--property=KillMode=control-group','--working-directory='+str(APP),'--setenv=HOME=/storage',
             '--setenv=TMPDIR='+d,'--',str(FAST),'--ignore-config','--verbose','--cache-dir',str(APP/'.yt-dlp-cache'),
             '--no-progress','--socket-timeout','15','--no-js-runtimes','--js-runtimes','node:'+str(NODE),
             '--no-playlist','--dump-single-json','--extractor-args','youtube:player_client=visionos;skip=hls',URL]
        t=time.monotonic(); print('TEST visionos_skip_hls',flush=True)
        with tempfile.TemporaryFile(dir=d) as f:
            p=subprocess.Popen(cmd,stdout=f,stderr=subprocess.PIPE,text=True,errors='replace')
            def stages():
                for line in p.stderr:
                    l=line.lower(); stage=None
                    if 'timed out' in l or 'retrying' in l: stage='NETWORK_RETRY'
                    elif 'downloading' in l and ('m3u8' in l or 'manifest' in l): stage='MANIFEST'
                    elif 'challenge' in l: stage='JS_CHALLENGE'
                    elif 'downloading' in l and 'player' in l: stage='PLAYER_API_OR_JS'
                    elif 'downloading webpage' in l: stage='WEBPAGE'
                    if stage: print('  %.2fs %s'%(time.monotonic()-t,stage),flush=True)
            thread=threading.Thread(target=stages,daemon=True); thread.start()
            try: p.wait(timeout=40)
            except subprocess.TimeoutExpired:
                subprocess.run(['systemctl','stop',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
                if p.poll() is None: p.kill(); p.wait()
                print('NO_PATCH: timeout',flush=True); return False
            thread.join(timeout=2); f.seek(0); raw=f.read(8*1024*1024+1)
        sec=time.monotonic()-t
        result=subprocess.CompletedProcess([],p.returncode,stdout=raw,stderr='')
        info=info_from(result)
        v,a=pairs(info) if info else ([],[])
        print('RESULT visionos_skip_hls %.2fs direct_video=%d direct_audio=%d'%(sec,len(v),len(a)),flush=True)
        if v: print('DIRECT_HEIGHTS: '+','.join(str(h) for h in sorted(set(f['height'] for f in v))),flush=True)
        if not any(str(f.get('vcodec','')).startswith(('avc1','h264')) and (f.get('height') or 0) >= 480 for f in v) or not any(str(f.get('acodec','')).startswith(('mp4a','aac')) for f in a):
            print('NO_PATCH: no compatible direct H.264/AAC VOD formats; existing engine retained',flush=True); return False
        if sec >= LIMIT:
            print('NO_PATCH: insufficient speed gain versus prior %.2fs baseline'%BASELINE,flush=True); return False
        return True


def main():
    stopped(); raw=TARGET.read_bytes(); mode=stat.S_IMODE(TARGET.stat().st_mode)
    if sys.argv[1:]==['--restore']:
        if not BACKUP.is_file() or transform(BACKUP.read_bytes())!=raw:
            raise RuntimeError('Source changed or rollback missing; no changes')
        atomic(TARGET,BACKUP.read_bytes(),mode); BACKUP.unlink()
        HELPER.unlink(missing_ok=True); print('RESTORED'); return
    if sys.argv[1:] not in ([],['--test']): raise RuntimeError('Unknown argument')
    if MARK.encode() in raw: print('ALREADY_INSTALLED'); return
    patched=transform(raw)
    if not all(os.access(p,os.X_OK) for p in (FAST,NODE)): raise RuntimeError('FAST_RUNTIME_MISSING')
    if not benchmark(): return
    if sys.argv[1:]==['--test']: print('TEST_PASSED: no application changes'); return
    stopped()
    if TARGET.read_bytes()!=raw or BACKUP.exists() or HELPER.exists(): raise RuntimeError('Source or rollback changed; no changes')
    helper=Path(__file__).read_bytes(); compile(helper,str(HELPER),'exec')
    atomic(BACKUP,raw,mode)
    try:
        atomic(HELPER,helper,0o644); atomic(TARGET,patched,mode)
    except BaseException:
        HELPER.unlink(missing_ok=True); BACKUP.unlink(missing_ok=True); raise
    print('QWER_VISION_PATCH_COMPLETE: visionOS direct-first VOD trial enabled; original extractor fallback retained',flush=True)

if __name__=='__main__':
    try: main()
    except Exception as e:
        print('ERROR:',e,file=sys.stderr); sys.exit(1)


# QWER_RESIDENT_API_V1
_qwer_resident_previous = try_fast

def try_fast(app, args, cmd, yx, log):
    try:
        import qwer_resident_engine as _qwer_resident
    except ImportError:
        return _qwer_resident_previous(app, args, cmd, yx, log)
    return _qwer_resident.call(app, args, cmd, yx, log, __import__(__name__), _qwer_resident_previous)
