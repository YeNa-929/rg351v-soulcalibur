import os, sys, socket, socketserver, select, threading, time
from urllib.parse import urlsplit
from pathlib import Path

ORIGINAL = Path(__file__).with_name('ffmpeg-linux-arm64.qwer-original')

def allowed(host):
    host = host.lower().rstrip('.')
    return any(host == d or host.endswith('.'+d) for d in ('googlevideo.com','youtube.com','ytimg.com'))

class Tunnel(socketserver.BaseRequestHandler):
    def handle(self):
        c = self.request
        c.settimeout(15)
        data = b''
        while b'\r\n\r\n' not in data and len(data) < 16384:
            b = c.recv(4096)
            if not b: return
            data += b
        try:
            head, rest = data.split(b'\r\n\r\n',1)
            method, authority, _ = head.split(b'\r\n',1)[0].decode('ascii').split(' ')
            host, port = authority.rsplit(':',1)
            if method != 'CONNECT' or port != '443' or not allowed(host):
                c.sendall(b'HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n'); return
            upstream = socket.create_connection((host,443),timeout=12)
        except Exception:
            try: c.sendall(b'HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n')
            except OSError: pass
            return
        with upstream:
            try:
                c.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
                if rest: upstream.sendall(rest)
                upstream.settimeout(20); c.settimeout(20)
                while True:
                    readable,_,_ = select.select([c,upstream],[],[],90)
                    if not readable: return
                    for s in readable:
                        b = s.recv(65536)
                        if not b: return
                        (upstream if s is c else c).sendall(b)
            except (OSError, ValueError): return

class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    def handle_error(self, request, address): pass

def wrap(args, original=ORIGINAL):
    inputs = [(i+1,urlsplit(args[i+1])) for i in range(len(args)-1) if args[i]=='-i' and args[i+1].startswith('https://')]
    if not inputs or not all(u.hostname and allowed(u.hostname) and u.port in (None,443) for _,u in inputs):
        os.execv(str(original),[str(original)]+args)
    server = Server(('127.0.0.1',0),Tunnel)
    proxy = 'http://127.0.0.1:%d' % server.server_address[1]
    owner = os.getpid()
    pid = os.fork()
    if pid == 0:
        try:
            # Do not retain the parent's SDL audio/video output pipe descriptors.
            keep = server.fileno()
            for item in os.listdir('/proc/self/fd'):
                fd = int(item)
                if fd > 2 and fd != keep:
                    try: os.close(fd)
                    except OSError: pass
            def watch():
                while os.getppid() == owner: time.sleep(0.5)
                os._exit(0)
            threading.Thread(target=watch,daemon=True).start()
            server.serve_forever(poll_interval=0.3)
        finally: os._exit(0)
    server.server_close()
    env = dict(os.environ, http_proxy=proxy, https_proxy=proxy, HTTP_PROXY=proxy, HTTPS_PROXY=proxy, no_proxy='', NO_PROXY='')
    # Explicit per-input option + environment for nested HTTPS requests.
    for i,_ in reversed(inputs): args[i-1:i-1] = ['-http_proxy',proxy]
    os.execve(str(original),[str(original)]+args,env)

if __name__ == '__main__':
    wrap(sys.argv[1:])
