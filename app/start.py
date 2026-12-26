#!/usr/bin/env python3
"""Hoopstash: the embroidery fonts and designs you own, in one studio, in your web browser.

It runs only on your computer. Nothing is uploaded anywhere. Your files are only read; what you make is saved in
Documents/Hoopstash. Close this window to stop it.

--window opens it in a window of its own (the Windows shortcut does this).

A contribution to the community by MrBuildWealth, https://mrbuildwealth.com
Use it however you like, and put your own name and logo on it.
"""
import os, sys, json, time, base64, socket, string, hashlib, threading, subprocess, urllib.parse, urllib.request, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

if sys.stdout is None:   # started without a black window (pythonw)
    sys.stdout = sys.stderr = open(os.devnull, 'w', encoding='utf-8')
if sys.version_info < (3, 8):
    sys.exit('Hoopstash needs Python 3.8 or newer. Get it from https://www.python.org/downloads/')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import makename as m, shelf, engine, autoimport, starter   # noqa: E402

BUILTIN = os.path.join(m.MINE, 'builtin')
m.FONTS = BUILTIN
SAVED = m.OUT
CONFIG = os.path.join(m.MINE, 'config.json')
HOME = os.path.expanduser('~')
MAX_BODY = 8_000_000
TERMS = 1   # raise this when TERMS.md changes in a way people should agree to again
LOCK = threading.Lock()
# says who is answering, so a copy running for another person on this computer is not taken for yours
HELLO = b'Hoopstash ' + hashlib.sha1(m.MINE.encode('utf-8', 'surrogateescape')).hexdigest()[:12].encode()


def settings():
    try:
        with open(CONFIG, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def keep(**changes):
    kept = dict(settings(), **changes)
    with open(CONFIG, 'w', encoding='utf-8') as fh:
        json.dump(kept, fh)


def folders():
    return [f for f in settings().get('folders', []) if os.path.isdir(f)]


def picture(data, kind):
    """A logo as the page drew it, or nothing."""
    data = str(data or '')
    if data and (not data.startswith(kind) or len(data) > 3_000_000):
        raise ValueError('That picture is too big to use as a logo.')
    return data


def use(chosen):
    """Look for designs and packs in these folders."""
    shelf.ROOTS[:] = list(chosen) + [os.path.join(m.MINE, 'designs'), SAVED]
    autoimport.WATCH[:] = list(chosen)
    state = autoimport.load()
    state.setdefault('_started', 1)   # so the packs already in a folder are unpacked, not only new ones
    state.pop('_stamp', None)
    autoimport.save(state)


def too_wide(path):
    real = os.path.realpath(path)
    home = os.path.realpath(HOME)
    return os.path.dirname(real) == real or home == real or home.startswith(real.rstrip(os.sep) + os.sep)


def browse(path):
    """The folders (and packs) inside one folder, for picking."""
    if path == 'drives' and os.name == 'nt':
        return {'path': 'drives', 'parent': None, 'dirs': [d + ':\\' for d in string.ascii_uppercase if os.path.exists(d + ':\\')], 'files': [], 'usable': False}
    path = os.path.abspath(path or HOME)
    if not os.path.isdir(path):
        path = HOME
    dirs, files = [], []
    try:
        for name in sorted(os.listdir(path), key=str.lower):
            if name.startswith('.'):
                continue
            full = os.path.join(path, name)
            if os.path.isdir(full):
                dirs.append(full)
            elif name.lower().endswith(('.zip', '.dst')):
                files.append(full)
    except OSError:
        return {'path': path, 'parent': os.path.dirname(path), 'dirs': [], 'files': [], 'usable': False,
                'error': 'Your computer did not let Hoopstash look in that folder.'}
    parent = os.path.dirname(path)
    if parent == path:
        parent = 'drives' if os.name == 'nt' else None
    return {'path': path, 'parent': parent, 'dirs': dirs, 'files': files, 'usable': not too_wide(path)}


def show(path):
    """Point at a saved file in Finder or Explorer; open a print page."""
    real = os.path.realpath(path)
    if not real.startswith(os.path.realpath(SAVED) + os.sep) or not os.path.isfile(real):
        raise ValueError('That file is not one Hoopstash saved.')
    pdf = real.lower().endswith('.pdf')
    if os.name == 'nt':
        os.startfile(real) if pdf else subprocess.Popen(['explorer', '/select,', real])
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', real] if pdf else ['open', '-R', real])
    else:
        subprocess.Popen(['xdg-open', real if pdf else os.path.dirname(real)])
    return {'path': real}


def answer(q):
    cmd = q.get('cmd')
    if cmd == 'folders':
        return {'folders': folders(), 'chosen': 'folders' in settings(), 'saved': SAVED, 'brand': settings().get('brand', ''), 'logo': settings().get('logo', ''), 'agreed': settings().get('agreed') == TERMS}
    if cmd == 'agree':
        keep(agreed=TERMS, agreedOn=time.strftime('%Y-%m-%d'))
        return {'agreed': True}
    if cmd == 'brand':
        kept = {'brand': str(q.get('name') or '').strip()[:40]}
        if 'logo' in q:
            kept['logo'] = picture(q['logo'], 'data:image/png;base64,')
            kept['logoPrint'] = picture(q.get('print'), 'data:image/jpeg;base64,') if kept['logo'] else ''
        keep(**kept)
        return {'brand': kept['brand']}
    if cmd == 'browse':
        return browse(q.get('path'))
    if cmd == 'setfolders':
        chosen = [os.path.abspath(f) for f in q.get('folders') or [] if os.path.isdir(f) and not too_wide(f)]
        keep(folders=chosen)
        use(chosen)
        shelf.index(True)
        return {'folders': chosen}
    if cmd == 'reveal':
        return show(q['path'])
    if cmd == 'bring':
        return engine.bring(q['path'])
    q.pop('out', None)
    if cmd in ('save', 'recent', 'open', 'mark', 'paper'):
        q['out'] = SAVED
    q.pop('brand', None); q.pop('logoJpg', None)
    if cmd == 'paper':
        kept = settings()
        q['brand'] = kept.get('brand', '')
        if kept.get('logoPrint'):
            q['logoJpg'] = base64.b64decode(kept['logoPrint'].split(',', 1)[1])
    return engine.handle(q)


def rpc(text):
    q = {}
    try:
        q = json.loads(text)
        with LOCK:
            reply = answer(q)
    except ValueError as e:
        reply = {'error': str(e)}
    except Exception as e:   # the page must always get an answer
        reply = {'error': 'Something went wrong: %s' % e}
    reply.update(id=q.get('id'), cmd=q.get('cmd'))
    for k in ('family', 'size', 'text'):
        if k in q:
            reply[k] = q[k]
    return json.dumps(reply).encode('utf-8')


class Door(BaseHTTPRequestHandler):
    """Only this computer, and only the Hoopstash page itself."""
    cards = b''
    heard = 0   # requests so far, to know when nobody is using it

    def log_message(self, *a):
        pass

    def ours(self):
        port = self.server.server_address[1]
        return (self.headers.get('Host') or '') in ('127.0.0.1:%d' % port, 'localhost:%d' % port)

    def out(self, code, body=b'', kind='text/html; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if not self.ours():
            return self.out(403, b'Not here.', 'text/plain')
        Door.heard += 1
        if path == '/hello':
            return self.out(200, HELLO, 'text/plain')
        if path == '/icon.ico':
            with open(os.path.join(HERE, 'icon.ico'), 'rb') as fh:
                return self.out(200, fh.read(), 'image/x-icon')
        if path in ('/', '/index.html'):
            with open(os.path.join(HERE, 'index.html'), 'rb') as fh:
                return self.out(200, fh.read())
        if path == '/cards.js':
            return self.out(200, Door.cards, 'application/javascript; charset=utf-8')
        return self.out(404, b'Not here.', 'text/plain')

    def do_POST(self):
        if not self.ours() or self.path != '/rpc' or self.headers.get('X-Hoopstash') != '1':
            return self.out(403, b'{}', 'application/json')
        Door.heard += 1
        size = int(self.headers.get('Content-Length') or 0)
        if not 0 <= size <= MAX_BODY:
            return self.out(413, b'{}', 'application/json')
        return self.out(200, rpc(self.rfile.read(size).decode('utf-8', 'replace')), 'application/json')


def ready():
    os.makedirs(SAVED, exist_ok=True)
    os.makedirs(os.path.join(m.MINE, 'designs'), exist_ok=True)
    starter.make(BUILTIN)
    use(folders())
    group = {'title': 'Starter', 'blurb': 'A plain alphabet that comes with Hoopstash.', 'cards': [engine.card(starter.NAME)]}
    Door.cards = ('var GROUPS = ' + json.dumps([group]) + ';').encode('utf-8')


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != 'nt'   # on Windows that would let two copies share one address
    daemon_threads = True


def running(address):
    try:
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with direct.open(address + 'hello', timeout=1) as r:
            return r.read(64) == HELLO
    except (OSError, ValueError):
        return False


def taken(port):
    """Whether something already listens there. Cheap on every computer, unlike knocking on a closed port."""
    with socket.socket() as s:
        if os.name != 'nt':
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(('127.0.0.1', port))
            return False
        except OSError:
            return True


def open_window(address):
    '''A window with no tabs or address bar (Edge or Chrome); otherwise the usual browser.'''
    for base in (os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles'), os.environ.get('LocalAppData')):
        for exe in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe'):
            full = base and os.path.join(base, exe)
            if full and os.path.isfile(full):
                subprocess.Popen([full, '--app=' + address])
                return
    webbrowser.open(address)


def stop_when_done(server, window):
    '''The program window closed: nothing keeps running behind it.'''
    heard, silent = -1, 0
    while True:
        if window:   # no way to see the window close, so stop after half an hour of nobody asking
            time.sleep(60)
            silent = silent + 1 if Door.heard == heard else 0
            heard = Door.heard
            if silent >= 30:
                server.shutdown()
                return
        else:   # the Mac program started us: leave when it does
            time.sleep(2)
            if os.getppid() == 1:
                os._exit(0)


def main():
    window = '--window' in sys.argv[1:]
    show_it = open_window if window else webbrowser.open
    quiet = bool(os.environ.get('HOOPSTASH_QUIET'))
    first = int(os.environ.get('HOOPSTASH_PORT') or 6260)
    for port in range(first, first + 10):   # already open: just show it
        address = 'http://127.0.0.1:%d/' % port
        if taken(port) and running(address):
            print('Hoopstash is open at %s' % address, flush=True)
            if not quiet:
                show_it(address)
            return
    ready()
    for port in range(first, first + 10):
        try:
            server = Server(('127.0.0.1', port), Door)
            break
        except OSError:
            continue
    else:
        sys.exit('Hoopstash could not start. Is it already open?')
    address = 'http://127.0.0.1:%d/' % port
    print('Hoopstash is open at %s\nLeave this window open while you use it. Close it to stop.' % address, flush=True)
    if not quiet:
        threading.Timer(0.6, show_it, [address]).start()
    if window or os.environ.get('HOOPSTASH_APP'):
        threading.Thread(target=stop_when_done, args=(server, window), daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
