"""Playback metadata only: short-lived warm process and bounded RAM cache."""
import atexit, collections, json, os, queue, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
BASE = Path(__file__).resolve().parent
MAX_LINE = 8 * 1024 * 1024
_lock = threading.Lock()
_cache = collections.OrderedDict()
_proc = None
_messages = None
_unit = None
_cooldown = 0


def metadata_request(args):
    if '--dump-single-json' not in args or '--no-playlist' not in args or not args:
        return False
    try:
        p = urlsplit(args[-1])
        return p.scheme == 'https' and p.hostname in ('www.youtube.com', 'youtube.com', 'm.youtube.com') and p.path == '/watch' and bool(parse_qs(p.query).get('v'))
    except ValueError:
        return False


def usable(info):
    if not isinstance(info, dict) or info.get('is_live') or info.get('live_status') in ('is_live', 'is_upcoming', 'post_live'):
        return False
    fs = [f for f in info.get('formats', []) if isinstance(f, dict) and isinstance(f.get('url'), str) and f['url'].startswith('https://')]
    return (any(f.get('vcodec', 'none') != 'none' and 0 < (f.get('height') or 0) <= 480 for f in fs)
            and any(f.get('acodec', 'none') != 'none' for f in fs))


def cacheable(info):
    if not usable(info) or not info.get('duration'):
        return False
    now = time.time()
    for f in info.get('formats', []):
        if not isinstance(f, dict) or not f.get('url'):
            continue
        try:
            p = urlsplit(f['url']); exp = parse_qs(p.query).get('expire', [])
            if exp and int(exp[0]) < now + 180:
                return False
        except (ValueError, TypeError):
            return False
    return True


def _reader(proc, messages):
    try:
        while True:
            line = proc.stdout.readline(MAX_LINE + 1)
            if not line or len(line) > MAX_LINE:
                break
            messages.put(line)
    except (OSError, ValueError):
        pass
    finally:
        messages.put(None)


def stop():
    global _proc, _messages, _unit
    p, unit = _proc, _unit
    _proc = _messages = _unit = None
    if p is None:
        return
    try:
        p.stdin.close()
    except (OSError, ValueError):
        pass
    try:
        p.wait(timeout=1)
    except subprocess.TimeoutExpired:
        if unit:
            try: subprocess.run(['systemctl', 'stop', unit], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            except (OSError, subprocess.TimeoutExpired): pass
        if p.poll() is None:
            p.kill()
            try: p.wait(timeout=2)
            except subprocess.TimeoutExpired: pass
    try: p.stdout.close()
    except (OSError, ValueError): pass


atexit.register(stop)


def receive(timeout):
    try: line = _messages.get(timeout=timeout)
    except queue.Empty: raise TimeoutError('warm worker response timeout')
    if line is None: raise RuntimeError('warm worker stopped')
    return json.loads(line)


def start():
    global _proc, _messages, _unit
    if _proc is not None and _proc.poll() is None:
        return
    stop()
    _unit = 'qwer-warm-%d-%d.service' % (os.getpid(), time.monotonic_ns() % 1000000000)
    tmp = BASE / '.yt-fast-tmp'; tmp.mkdir(exist_ok=True)
    cmd = ['systemd-run', '--quiet', '--wait', '--pipe', '--collect', '--unit=' + _unit,
           '--property=MemoryMax=384M', '--property=MemorySwapMax=0', '--property=CPUQuota=200%',
           '--property=Nice=5', '--property=RuntimeMaxSec=240s', '--property=TimeoutStopSec=3s',
           '--property=KillMode=control-group', '--working-directory=' + str(BASE),
           '--setenv=HOME=/storage', '--setenv=TMPDIR=' + str(tmp), '--', '/usr/bin/python3',
           str(BASE / 'qwer_warm_worker.py'), str(BASE / 'qwer-yt-dlp.pyz')]
    _proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    _messages = queue.Queue()
    threading.Thread(target=_reader, args=(_proc, _messages), daemon=True).start()
    if receive(15).get('ready') != '2026.12.14.235905':
        raise RuntimeError('worker version mismatch')


def warm(args):
    start()
    cleaned = []; skip = False
    for a in args:
        if skip:
            skip = False; continue
        if a == '--js-runtimes':
            skip = True; continue
        if a in ('--no-js-runtimes', '--no-warnings', '--ignore-errors'):
            continue
        cleaned.append(a)
    cleaned = ['--no-js-runtimes', '--js-runtimes', 'node:' + str(BASE / 'yt-fast-runtime' / 'qwer-node')] + cleaned
    _proc.stdin.write(json.dumps(cleaned).encode('utf-8') + b'\n'); _proc.stdin.flush()
    reply = receive(65)
    if not reply.get('ok') or not usable(reply.get('info')):
        raise RuntimeError('no usable warm metadata')
    return reply['info']


def run(app, args, timeout, previous, log):
    global _cooldown
    if not metadata_request(args):
        return previous(args, timeout=timeout)
    started = time.monotonic()
    key = tuple(args)
    with _lock:
        entry = _cache.get(key)
        if entry and time.monotonic() - entry[0] < 120:
            _cache.move_to_end(key)
            log('WARM cache hit seconds=%.2f' % (time.monotonic() - started), 'YTDLP')
            return subprocess.CompletedProcess(args, 0, stdout=entry[1], stderr='')
        _cache.pop(key, None)
        result = None
        if (BASE / 'qwer-yt-dlp.pyz').is_file() and time.monotonic() >= _cooldown:
            try:
                info = warm(args)
                raw = json.dumps(info, ensure_ascii=True)
                result = subprocess.CompletedProcess(args, 0, stdout=raw, stderr='')
                log('WARM metadata seconds=%.2f' % (time.monotonic() - started), 'YTDLP')
            except Exception as e:
                stop(); _cooldown = time.monotonic() + 180
                log('WARM fallback %s seconds=%.2f' % (type(e).__name__, time.monotonic() - started), 'YTDLP')
        if result is None:
            result = previous(args, timeout=timeout)
        try:
            if result.returncode == 0 and result.stdout and len(result.stdout) <= 2 * 1024 * 1024:
                info = json.loads(result.stdout.strip().split('\n')[0])
                if cacheable(info):
                    _cache[key] = (time.monotonic(), result.stdout)
                    while len(_cache) > 3: _cache.popitem(last=False)
        except (ValueError, TypeError, AttributeError, KeyError):
            pass
        return result
