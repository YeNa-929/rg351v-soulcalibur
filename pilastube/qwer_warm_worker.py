"""Local stdio-only persistent yt-dlp API worker; no network listener."""
import contextlib, json, select, sys, time
MAX = 8 * 1024 * 1024
wire = sys.stdout

def emit(value):
    s = json.dumps(value, ensure_ascii=True, separators=(',', ':'))
    if len(s) > MAX - 1:
        s = '{"ok":false,"error":"metadata too large"}'
    wire.write(s + '\n'); wire.flush()

def main():
    sys.path.insert(0, sys.argv[1])
    with contextlib.redirect_stdout(sys.stderr):
        import yt_dlp
        from yt_dlp.version import __version__
        import yt_dlp_ejs
    class Logger:
        def debug(self, msg): pass
        def info(self, msg): pass
        def warning(self, msg): pass
        def error(self, msg): pass
    emit({'ready': __version__})
    session = None; key = None; count = 0
    try:
        while count < 8:
            if not select.select([sys.stdin], [], [], 90)[0]: break
            line = sys.stdin.readline(65536)
            if not line: break
            try:
                args = json.loads(line)
                if not isinstance(args, list) or not args or not all(isinstance(a, str) for a in args): raise ValueError('args')
                new_key = tuple(args[:-1])
                with contextlib.redirect_stdout(sys.stderr):
                    if new_key != key or session is None:
                        if session is not None: session.close()
                        session = None
                        parsed = yt_dlp.parse_options(args)
                        opts = dict(parsed.ydl_opts)
                        opts.update(quiet=True, no_warnings=True, logger=Logger(), simulate=True,
                                    skip_download=True, ignoreerrors=False, dump_single_json=False,
                                    forcejson=False, noplaylist=True)
                        session = yt_dlp.YoutubeDL(opts)
                        key = new_key
                    info = session.extract_info(args[-1], download=False)
                    info = session.sanitize_info(info)
                emit({'ok': True, 'info': info})
            except (Exception, SystemExit) as e:
                emit({'ok': False, 'error': type(e).__name__})
                break
            count += 1
    finally:
        if session is not None:
            try: session.close()
            except Exception: pass

if __name__ == '__main__': main()
