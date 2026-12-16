#!/usr/bin/env python3
"""Click-only resident yt-dlp API for QWER TUBE. No video prefetch, no OS changes."""
import ast, atexit, hashlib, json, os, queue, re, stat, subprocess, sys, tempfile, threading, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from urllib.request import urlopen
APP=Path('/storage/roms/ports/pilastube')
TARGET=APP/'PilasTube.py'; VISION=APP/'qwer_vision_patch.py'
HELPER=APP/'qwer_resident_engine.py'; PYZ=APP/'qwer-resident.pyz'
BACKUP=APP/'PilasTube.py.before-resident'; VBACKUP=APP/'qwer_vision_patch.py.before-resident'
TAG='2026.12.14.235905'; BASE='https://github.com/yt-dlp/yt-dlp-nightly-builds/releases/download/'+TAG+'/'
MARK='# QWER_RESIDENT_API_V1'; MAX=8*1024*1024
DUMMY='https://www.youtube.com/watch?v=1dzoJvvjrm8'

def mem_available():
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'): return int(line.split()[1])//1024
    except (OSError,ValueError): pass
    return 0

def video_id(url):
    try:
        p=urlsplit(url); v=parse_qs(p.query).get('v',[''])[0]
        if p.scheme=='https' and p.hostname in ('www.youtube.com','youtube.com','m.youtube.com') and p.path=='/watch' and re.fullmatch(r'[A-Za-z0-9_-]{11}',v): return v
    except (ValueError,TypeError): pass
    return None

def normalized(app,args,vision):
    if not args or not video_id(args[-1]) or '--no-playlist' not in args or '--dump-single-json' not in args: return None
    if app.prefs.get('proxy','') or app.prefs.get('player_client','Default')!='Default': return None
    blocked={'--cookies','--cookies-from-browser','--username','--password','-u','-p','--netrc','-n','--netrc-location','--netrc-cmd','--add-header','--add-headers','--proxy','--source-address','--config-locations','--exec','--exec-before-download','--plugin-dirs','--remote-components','--use-extractors','--ies'}
    if any(x.split('=',1)[0] in blocked for x in args): return None
    out=[]; i=0
    while i<len(args):
        x=args[i]; i+=1
        if x=='--js-runtimes':
            if i==len(args): return None
            i+=1; continue
        if x.startswith('--js-runtimes=') or x in ('--no-js-runtimes','--no-warnings','--ignore-errors'): continue
        out.append(x)
    if '--ignore-config' not in out: return None
    out=vision.skip_args(out)
    if out is None: return None
    return ['--no-js-runtimes','--use-extractors','youtube']+out

def public_vod(info,vid):
    return (isinstance(info,dict) and info.get('id')==vid and bool(info.get('title')) and bool(info.get('duration'))
            and not info.get('is_live') and info.get('live_status') not in ('is_live','is_upcoming','post_live')
            and not info.get('age_limit',0) and info.get('availability') in (None,'public'))

# QWER_RESIDENT_LIFECYCLE_V2
def compatibility_reason(app,args,info,vision,yx):
    if not public_vod(info,video_id(args[-1])): return 'NOT_PUBLIC_VOD'
    videos,audios=vision.pairs(info)
    if not videos: return 'NO_DIRECT_VIDEO'
    if not audios: return 'NO_DIRECT_AUDIO'
    quality=getattr(app,'session_quality',None) or app.prefs.get('quality','Auto')
    codec=getattr(app,'session_codec',None) or app.prefs.get('video_codec','Auto')
    v,a,height,_=yx.select_formats(info,quality,codec,audio_lang=app._current_audio_lang())
    vf=[f for f in videos if f.get('url')==v]; af=[f for f in audios if f.get('url')==a]
    q=re.search(r'\d{3,4}',str(quality))
    if not vf: return 'SELECTED_VIDEO_NOT_DIRECT'
    if q and not (height and int(height)>=int(q.group())): return 'QUALITY_FLOOR'
    if not (af or (not a and any(vision.acodec(f) for f in vf))): return 'SELECTED_AUDIO_NOT_DIRECT'
    return 'OK'

def compatible(app,args,info,vision,yx):
    return compatibility_reason(app,args,info,vision,yx)=='OK'

def memory_note(s):
    # Read only, avoid systemctl calls on the hot path. Values are MiB.
    result=['available_MiB='+str(mem_available())]
    if s.unit:
        base=Path('/sys/fs/cgroup/system.slice')/s.unit
        for k in ('current','peak','max'):
            try:
                v=(base/('memory.'+k)).read_text().strip()
                result.append(k+'_MiB='+str(int(v)//1048576 if v.isdigit() else v))
            except (OSError,ValueError): pass
        try:
            events=dict(x.split() for x in (base/'memory.events').read_text().splitlines())
            result.extend(k+'='+events[k] for k in ('max','oom','oom_kill') if k in events)
        except (OSError,ValueError): pass
    return ' '.join(result)

# Worker: imports only, then waits on a private stdio pipe. No listening socket.
def worker(parent):
    import contextlib
    wire=sys.stdout
    def emit(obj):
        raw=json.dumps(obj,ensure_ascii=True,separators=(',',':'))
        if len(raw)>MAX-1: raw='{"ok":false,"error":"oversize"}'
        wire.write(raw+'\n'); wire.flush()
    def watchdog():
        while True:
            if not Path('/proc/%d'%parent).exists() or (0<mem_available()<128): os._exit(75)
            time.sleep(2)
    threading.Thread(target=watchdog,daemon=True).start()
    sys.path.insert(0,str(PYZ)); t=time.monotonic(); session=None; key=None
    try:
        with contextlib.redirect_stdout(sys.stderr):
            from yt_dlp import YoutubeDL, parse_options
            from yt_dlp.version import __version__
        if __version__!=TAG: raise RuntimeError('version')
        class Logger:
            def debug(self,*a,**k): pass
            def info(self,*a,**k): pass
            def warning(self,*a,**k): pass
            def error(self,*a,**k): pass
        def configure(args):
            nonlocal session,key
            k=tuple(args[:-1])
            if session is not None and key==k: return
            if session is not None: session.close(); session=None
            parsed=parse_options(args); opts=dict(parsed.ydl_opts)
            opts.update(quiet=True,noprogress=True,skip_download=True,simulate=True,dump_single_json=False,forcejson=False,ignoreerrors=False,logger=Logger())
            session=YoutubeDL(opts); key=k
        for line in iter(lambda:sys.stdin.readline(65537),''):
            try:
                if len(line)>65536: raise ValueError('request length')
                msg=json.loads(line); args=msg['args']; op=msg['op']
                if not isinstance(args,list) or not all(isinstance(x,str) for x in args) or not args or not video_id(args[-1]): raise ValueError('request')
                with contextlib.redirect_stdout(sys.stderr):
                    configure(args)
                    if op=='init': info=None
                    elif op=='extract':
                        info=session.extract_info(args[-1],download=False)
                        info=session.sanitize_info(info)
                        if not public_vod(info,video_id(args[-1])):
                            emit({'ok':False,'error':'NOT_PUBLIC_VOD'}); continue
                    else: raise ValueError('operation')
                if op=='init': emit({'ready':TAG,'seconds':time.monotonic()-t})
                else: emit({'ok':True,'info':info})
            except (Exception,SystemExit) as e:
                name=type(e).__name__
                emit({'ok':False,'error':name})
                if name in ('DownloadError','ExtractorError') and locals().get('op')=='extract': continue
                return 1
    except (Exception,SystemExit) as e:
        try: emit({'ok':False,'error':type(e).__name__})
        except OSError: pass
        return 1
    finally:
        if session is not None:
            try: session.close()
            except Exception: pass
    return 0

class Resident:
    def __init__(self):
        self.lock=threading.RLock(); self.p=None; self.unit=None; self.messages=None
        self.ready=False; self.started=0.; self.next_start=0.; self.last_tick=0.
    def note(self,log,msg):
        try: log('RESIDENT '+msg,'YTDLP')
        except Exception: pass
    @staticmethod
    def reader(p,messages):
        try:
            while True:
                raw=p.stdout.readline(MAX+1)
                if not raw or len(raw)>MAX: break
                messages.put(raw)
        except (OSError,ValueError): pass
        finally: messages.put(None)
    def send(self,msg):
        data=json.dumps(msg,ensure_ascii=True).encode()+b'\n'
        if len(data)>8192: raise ValueError('request too large')
        self.p.stdin.write(data); self.p.stdin.flush()
    def receive(self,timeout):
        try: data=self.messages.get(timeout=timeout)
        except queue.Empty: raise TimeoutError('worker')
        if data is None: raise RuntimeError('worker exit')
        return json.loads(data)
    def stop(self,delay=0):
        p,unit=self.p,self.unit
        self.p=self.unit=self.messages=None; self.ready=False
        self.next_start=max(self.next_start,time.monotonic()+delay)
        if p is None: return
        try: p.stdin.close()
        except (OSError,ValueError): pass
        if p.poll() is None:
            try: subprocess.run(['systemctl','stop',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
            except (OSError,subprocess.TimeoutExpired): pass
            try: p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                p.kill()
                try: p.wait(timeout=1)
                except subprocess.TimeoutExpired: pass
        try: p.stdout.close()
        except (OSError,ValueError): pass
    def start(self,app,log,vision):
        if self.p is not None or time.monotonic()<self.next_start or mem_available()<350: return
        args=normalized(app,app._ytdlp_args(for_video=True)+['--no-playlist','--dump-single-json',DUMMY],vision)
        if args is None: self.next_start=time.monotonic()+30; return
        self.unit='qwer-resident-%d-%d.service'%(os.getpid(),time.monotonic_ns()%1000000000)
        tmp=APP/'.yt-fast-tmp'; tmp.mkdir(exist_ok=True)
        cmd=['systemd-run','--quiet','--wait','--pipe','--collect','--unit='+self.unit,
             '--property=MemoryMax=384M','--property=MemorySwapMax=0','--property=CPUQuota=200%',
             '--property=Nice=5','--property=RuntimeMaxSec=7200s','--property=TimeoutStopSec=2s',
             '--property=KillMode=control-group','--working-directory='+str(APP),
             '--setenv=HOME=/storage','--setenv=TMPDIR='+str(tmp),'--',sys.executable,'-B',str(HELPER),'--worker',str(os.getpid())]
        try:
            self.p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            self.messages=queue.Queue(); self.started=time.monotonic(); self.ready=False
            threading.Thread(target=self.reader,args=(self.p,self.messages),daemon=True).start()
            self.send({'op':'init','args':args}); self.note(log,'START (engine only)')
        except Exception as e:
            self.stop(300); self.note(log,'START_FAILED '+type(e).__name__)
    def check_ready(self,log,wait=0):
        if self.ready: return True
        if self.p is None: return False
        try: msg=self.receive(wait)
        except TimeoutError: return False
        except Exception:
            self.stop(300); self.note(log,'WORKER_EXIT'); return False
        if msg.get('ready')!=TAG:
            self.stop(300); self.note(log,'INIT_FAILED'); return False
        self.ready=True; self.note(log,'READY seconds=%.2f '%float(msg['seconds'])+memory_note(self)); return True

_state=Resident()
@atexit.register
def close():
    with _state.lock: _state.stop()

def tick(app,log):
    # Main UI: no video selection inspection, no metadata fetch. Only initialize engine.
    s=_state; now=time.monotonic()
    if now-s.last_tick<.5: return
    s.last_tick=now
    if not s.lock.acquire(False): return
    try:
        if s.p is not None:
            if s.p.poll() is not None:
                s.stop(60); s.note(log,'WORKER_EXIT')
            elif not s.ready:
                s.check_ready(log)
                if s.p is not None and not s.ready and now-s.started>35: s.stop(300)
            return
        busy=('is_loading_video','is_playing','player_process','autoplay_countdown','wizard_active','login_active','_ytdlp_update_popup')
        if any(getattr(app,x,False) for x in busy): return
        if not getattr(app,'running',False): return
        import qwer_vision_patch as vision
        s.start(app,log,vision)
    except Exception as e:
        s.next_start=now+300; s.note(log,'INIT_SKIPPED '+type(e).__name__)
    finally: s.lock.release()

# QWER_RESIDENT_STREAM_V3
def resident_stream_probe(app,info,yx):
    # Same executable/network bridge and selected streams as the built-in player.
    # Do not change headers, credentials, URL signatures or access restrictions.
    quality=getattr(app,'session_quality',None) or app.prefs.get('quality','Auto')
    codec=getattr(app,'session_codec',None) or app.prefs.get('video_codec','Auto')
    v,a,_,_=yx.select_formats(info,quality,codec,audio_lang=app._current_audio_lang())
    def valid(u):
        p=urlsplit(u or '')
        h=p.hostname or ''
        return p.scheme=='https' and (h=='googlevideo.com' or h.endswith('.googlevideo.com')) and p.port in (None,443) and not p.username and not p.password
    if not valid(v) or (a and not valid(a)): return 'PROBE_UNSUPPORTED_URL'
    exe=APP/'ffmpeg-linux-arm64'
    if not os.access(exe,os.X_OK): return 'PROBE_NO_FFMPEG'
    cmd=[str(exe),'-hide_banner','-nostdin','-loglevel','error','-nostats','-xerror',
         '-rw_timeout','3000000','-i',v]
    if a: cmd+=['-rw_timeout','3000000','-i',a]
    cmd+=['-map','0:v:0','-map','1:a:0' if a else '0:a:0','-c','copy','-t','0.1','-f','null','-']
    try:
        p=subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=8)
    except subprocess.TimeoutExpired: return 'PROBE_TIMEOUT'
    except OSError: return 'PROBE_EXEC_ERROR'
    msg=p.stderr.lower()
    if b'403 forbidden' in msg or b'http error 403' in msg: return 'HTTP_403'
    if b'401 unauthorized' in msg or b'http error 401' in msg: return 'HTTP_401'
    if p.returncode or msg.strip(): return 'PROBE_FFMPEG_ERROR'
    return 'OK'

def call(app,args,cmd,yx,log,vision,previous):
    s=_state
    with s.lock:
        candidate=None
        try: candidate=normalized(app,args,vision)
        except Exception: pass
        if candidate and s.p is not None:
            try:
                if not s.check_ready(log,0):
                    # If initialization is almost done, let it finish, rather than
                    # killing a 12-19 second import and starting from scratch.
                    if s.p is not None and time.monotonic()-s.started>=12:
                        s.note(log,'WAIT_READY (max 6s)')
                        s.check_ready(log,6)
                if not s.ready:
                    if s.p is not None:
                        s.note(log,'EARLY_CLICK cold fallback '+memory_note(s))
                        # Only overlap a cold extractor if there is enough room for
                        # its full 384MiB limit plus 128MiB safety margin.
                        if mem_available()<512: s.stop(5)
                else:
                    t=time.monotonic(); s.send({'op':'extract','args':candidate})
                    reply=s.receive(18)
                    info=reply.get('info') if reply.get('ok') else None
                    if reply.get('ok'):
                        reason=compatibility_reason(app,args,info,vision,yx)
                    else:
                        reason=reply.get('error','WORKER_ERROR')
                        if reason not in ('NOT_PUBLIC_VOD','DownloadError','ExtractorError','oversize'):
                            raise RuntimeError('worker protocol or extraction error')
                    if reason=='OK':
                        pt=time.monotonic()
                        reason=resident_stream_probe(app,info,yx)
                        s.note(log,'STREAM_CHECK '+reason+' seconds=%.2f'%(time.monotonic()-pt))
                    if reason=='OK':
                        raw=json.dumps(info,ensure_ascii=True)
                        if len(raw)<=MAX:
                            s.note(log,'HIT seconds=%.2f '%(time.monotonic()-t)+memory_note(s))
                            return subprocess.CompletedProcess(args,0,stdout=raw,stderr='')
                        reason='oversize'
                    s.note(log,'VIDEO_REJECT '+reason+' seconds=%.2f '%(time.monotonic()-t)+memory_note(s))
                    # Per-video failure does not mean the engine is broken.
                    # Preserve it only with enough RAM for safe legacy fallback.
                    if s.p is not None and (s.p.poll() is not None or mem_available()<512):
                        s.stop(5); s.note(log,'RESTART_FOR_MEMORY_OR_EXIT')
            except Exception as e:
                s.note(log,'FALLBACK '+type(e).__name__+' '+memory_note(s))
                s.stop(60)
        # Other requests also must not overlap with a memory-heavy worker if
        # insufficient RAM is available. Preserve the original fallback.
        if s.p is not None and mem_available()<512:
            s.note(log,'COLD_FALLBACK releasing resident '+memory_note(s)); s.stop(5)
        return previous(app,args,cmd,yx,log)


def transform_app(raw):
    s=raw.decode('utf-8')
    if MARK in s or '# QWER_PREFETCH_V1' in s or '# QWER_VISION_FAST_V1' not in s or '# QWER_WARM_V1' not in s: raise RuntimeError('unexpected app source; no changes')
    cls=[n for n in ast.parse(s).body if isinstance(n,ast.ClassDef) and n.name=='PilasTubeApp']
    if len(cls)!=1: raise RuntimeError('app class mismatch')
    methods={n.name:n for n in cls[0].body if isinstance(n,ast.FunctionDef)}
    if not all(k in methods for k in ('run','_ytdlp_args')): raise RuntimeError('app interface mismatch')
    loops=[n for n in methods['run'].body if isinstance(n,ast.While) and ast.unparse(n.test)=='self.running']
    if len(loops)!=1 or not loops[0].body or loops[0].body[0].col_offset!=12: raise RuntimeError('main loop mismatch')
    lines=s.splitlines(keepends=True); at=loops[0].body[0].lineno-1
    lines[at:at]=['''            # QWER_RESIDENT_API_V1
            try:
                from qwer_resident_engine import tick as _qwer_resident_tick
                _qwer_resident_tick(self, LOG)
            except Exception:
                pass
''']
    out=''.join(lines).encode(); compile(out,str(TARGET),'exec'); return out

def transform_vision(raw):
    s=raw.decode('utf-8'); tree=ast.parse(s)
    if MARK in s or not all(any(isinstance(n,ast.FunctionDef) and n.name==k for n in tree.body) for k in ('try_fast','skip_args','pairs','acodec')): raise RuntimeError('vision helper mismatch')
    s+='''\n\n# QWER_RESIDENT_API_V1
_qwer_resident_previous = try_fast

def try_fast(app, args, cmd, yx, log):
    try:
        import qwer_resident_engine as _qwer_resident
    except ImportError:
        return _qwer_resident_previous(app, args, cmd, yx, log)
    return _qwer_resident.call(app, args, cmd, yx, log, __import__(__name__), _qwer_resident_previous)
'''
    out=s.encode(); compile(out,str(VISION),'exec'); return out

def atomic(p,data,mode):
    fd,tmp=tempfile.mkstemp(prefix='.qwer-resident-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp,mode); os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def stopped():
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try: a=p.read_bytes().split(b'\0')
        except OSError: continue
        if any(x==b'PilasTube.py' or x.endswith(b'/PilasTube.py') for x in a): raise RuntimeError('EXIT_QWER_TUBE_FIRST')

def get(name,limit):
    with urlopen(BASE+name,timeout=20) as r: raw=r.read(limit+1)
    if len(raw)>limit: raise ValueError('asset too large')
    return raw

def main():
    stopped(); a=TARGET.read_bytes(); v=VISION.read_bytes(); am=stat.S_IMODE(TARGET.stat().st_mode); vm=stat.S_IMODE(VISION.stat().st_mode)
    if sys.argv[1:]==['--restore']:
        if not BACKUP.is_file() or not VBACKUP.is_file() or transform_app(BACKUP.read_bytes())!=a or transform_vision(VBACKUP.read_bytes())!=v: raise RuntimeError('rollback mismatch; no changes')
        atomic(TARGET,BACKUP.read_bytes(),am); atomic(VISION,VBACKUP.read_bytes(),vm)
        for p in (BACKUP,VBACKUP,HELPER,PYZ): p.unlink(missing_ok=True)
        print('QWER_RESIDENT_RESTORED'); return
    if sys.argv[1:]: raise RuntimeError('unknown argument')
    if MARK.encode() in a and MARK.encode() in v and HELPER.is_file() and PYZ.is_file(): print('ALREADY_INSTALLED'); return
    if any(p.exists() for p in (BACKUP,VBACKUP,HELPER,PYZ)): raise RuntimeError('previous resident files exist; no changes')
    if (APP/'qwer-yt-dlp.pyz').exists(): raise RuntimeError('old warm worker enabled; no changes')
    ap=transform_app(a); vp=transform_vision(v)
    h=[m.group(1).lower() for line in get('SHA2-256SUMS',65536).decode('ascii').splitlines() if (m:=re.fullmatch(r'([a-fA-F0-9]{64})\s+\*?yt-dlp',line.strip()))]
    pyz=get('yt-dlp',12*1024*1024)
    if len(h)!=1 or hashlib.sha256(pyz).hexdigest()!=h[0]: raise RuntimeError('zipapp checksum mismatch')
    print('OFFICIAL_ZIPAPP_VERIFIED',flush=True)
    helper=Path(__file__).read_bytes(); compile(helper,str(HELPER),'exec')
    stopped()
    if TARGET.read_bytes()!=a or VISION.read_bytes()!=v: raise RuntimeError('source changed; no changes')
    try:
        atomic(BACKUP,a,am); atomic(VBACKUP,v,vm); atomic(PYZ,pyz,0o644); atomic(HELPER,helper,0o644)
        atomic(VISION,vp,vm); atomic(TARGET,ap,am)
    except BaseException:
        atomic(TARGET,a,am); atomic(VISION,v,vm)
        for p in (BACKUP,VBACKUP,HELPER,PYZ): p.unlink(missing_ok=True)
        raise
    print('QWER_RESIDENT_INSTALL_COMPLETE: click-only API; existing visionOS fallback and cache retained',flush=True)

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--worker': sys.exit(worker(int(sys.argv[2])))
    try: main()
    except (Exception,KeyboardInterrupt) as e: print('ERROR:',str(e),file=sys.stderr); sys.exit(1)
