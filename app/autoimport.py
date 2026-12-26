#!/usr/bin/python3
"""Zips in your folders unpack by themselves: their DST designs are copied into Hoopstash's own folder (one folder per pack),
and a letter set is offered as a font. Your files are only ever read; nothing is moved or deleted."""
import os, re, io, json, zipfile, threading, time
import makename as m, importer, shelf

WATCH = []   # the folders you chose (start.py fills this in)
DEST = os.path.join(m.MINE, 'designs')
STATE = os.path.join(m.MINE, 'imported.json')
MAX_ZIP = 400_000_000; MAX_DST = 6_000_000

_lock = threading.Lock(); _done = []; _busy = False

def load():
    try: return json.load(open(STATE, encoding='utf-8'))
    except (OSError, ValueError): return {}

def save(st):
    os.makedirs(m.MINE, exist_ok=True)
    tmp = STATE + '.new'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(st, f)
    os.replace(tmp, STATE)

def zips():
    """Every zip in the watched folders, a few levels down, skipping app bundles and hidden folders."""
    for root in WATCH:
        base = root.rstrip(os.sep).count(os.sep)
        for d, dn, fn in os.walk(root):
            dn[:] = [x for x in dn if not x.startswith('.') and x != '__MACOSX' and not x.endswith('.app') and x != 'node_modules'
                     and d.count(os.sep) - base < 4]
            for f in sorted(fn):
                if f.lower().endswith('.zip') and not f.startswith('.'):
                    p = os.path.join(d, f)
                    try:
                        st = os.stat(p)
                        if 2000 < st.st_size < MAX_ZIP: yield p, '%d-%d' % (st.st_size, int(st.st_mtime))
                    except OSError: pass

def pack_name(path):
    s = os.path.basename(path)[:-4]
    s = re.sub(r'(?i)[-_ ]?\d{8}t\d+z[-_ ]?\d*[-_ ]?\d*|[_ ]?\d{10,}[_ ]?(pattern)?|\(\d+\)|[_]+', ' ', s)
    s = re.sub(r'(?i)\b(dst|files?|formats?|download(ed)?)\b', ' ', s)
    return ' '.join(s.split()).strip(' -') or 'New purchase'

def have():
    """(file name, size) of every design already on the shelf, so a design is never added twice."""
    return {(os.path.basename(e['path']).lower(), os.path.getsize(e['path'])) for e in shelf.index() if os.path.exists(e['path'])}

def one(path, seen):
    """Bring one zip in. Returns {pack, count, font} or None when it holds nothing new."""
    try: fonts, _, _ = importer.scan(path)
    except Exception: fonts = {}
    new = []; lettered = 0
    for parts, f, read in importer.files(path):
        if not f.lower().endswith('.dst'): continue
        stem = f[:-4]
        key = tuple(dict.fromkeys(r for r in (importer.residual(importer.spelled(x)) for x in parts) if r))
        if ('/'.join(key) in fonts) or (not key and fonts) or shelf.letter(stem):   # a letter of a font, never a design
            lettered += 1; continue
        try: data = read()
        except Exception: continue
        if len(data) <= 512 or len(data) > MAX_DST: continue
        k = (f.lower(), len(data))
        if k in seen: continue
        seen.add(k); new.append((parts, f, data))
    out = {'pack': pack_name(path), 'count': 0, 'font': path if fonts else None}
    if new:
        here = os.path.join(DEST, out['pack'])
        for parts, f, data in new:
            sub = [re.sub(r'[\\/:]+', '-', x).strip() for x in parts[1:] if x.strip()]
            sub = [x for x in sub if x.lower() != out['pack'].lower()]
            folder = os.path.join(here, *sub[-2:]) if sub else here
            os.makedirs(folder, exist_ok=True)
            target = os.path.join(folder, f)
            if not os.path.exists(target):
                with open(target + '.part', 'wb') as fh: fh.write(data)
                os.replace(target + '.part', target)
        out['count'] = len(new)
    return out if (out['count'] or out['font']) else None

def stamp():
    """Changes when anything is added to a watched folder's top level: cheap enough to ask every time."""
    out = []
    for root in WATCH:
        try: out.append(int(os.stat(root).st_mtime))
        except OSError: out.append(0)
    return out

def run():
    global _busy
    try:
        st = load(); first = '_started' not in st
        if first:
            # no folder chosen yet: start from today
            for p, k in zips(): st[p] = k
            st['_started'] = int(time.time()); st['_stamp'] = stamp(); save(st); return
        now = stamp(); moved = st.get('_stamp') != now
        todo = [(p, k) for p, k in zips() if st.get(p) != k and time.time() - os.path.getmtime(p) > 4]
        if not todo and not moved: return
        seen = have() if todo else set()
        for p, k in todo:
            try: r = one(p, seen)
            except Exception: r = None
            st[p] = k
            if r:
                with _lock: _done.append(dict(r, zip=p))
        st['_stamp'] = now; save(st)
        shelf.index(True)   # loose files dropped in Downloads show up too
        if moved and not todo:
            with _lock: _done.append({'pack': '', 'count': 0, 'font': None, 'fresh': True})
    finally:
        _busy = False

def poll():
    """Start a look at the watched folders if none is running; hand back what has been brought in since the last poll."""
    global _busy
    with _lock:
        if not _busy:
            _busy = True
            threading.Thread(target=run, daemon=True).start()
        out = list(_done); _done.clear()
        return {'brought': out, 'busy': _busy}
