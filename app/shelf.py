#!/usr/bin/python3
"""The design shelf: every DST design in the folders you chose. Files are only ever read."""
import os, re, base64
import filecmp
import makename as m

HOME = os.path.expanduser('~')
# folders looked through, newest purchases included; MINE/designs is for anything dropped in by hand
# the folders you chose (start.py fills this in); MINE/designs is where packs are unpacked to
ROOTS = [os.path.join(m.MINE, 'designs')]
PAGE = 60
# a folder of ready-sorted sets, one folder per design
SETS = os.path.join(m.MINE, 'designs', 'Sets')
_index = None
import threading
_lock = threading.RLock()

# a folder of font letters; the shelf takes only the decorations out of it, the Names side has the letters
FONTISH = re.compile(r'(?i)font|(^|/)[12] (fonts|numbers)|alphabet|letter')
DECOR = re.compile(r'(?i)(?<![a-z])(heart|bow|ribbon|ornament|slash|swash|star|flower|crest|frame)s?(?![a-z])')
OTHERS = ('.pes', '.emb')
counts = {}

def letter(stem):
    """A single letter or digit, with or without its size in the name (C_2.5 inches). A name that is only a size is a design."""
    return len(stem) <= 2 or 0 < len(bare(stem)) <= 2

def pack(folder):
    """The bundle a design came in, as a person would call it."""
    parts = folder.split('/')
    for i, p in enumerate(parts[:-1]):
        if p.lower().endswith(' designs'):
            return parts[i + 1]
    return parts[0] or 'Loose designs'

def index(fresh=False):
    with _lock:
        return _build(fresh)

def _build(fresh=False):
    """One entry per design. Plain font letters and exact copies are left out and counted; PES or EMB with no DST is listed."""
    global _index
    if _index is not None and not fresh:
        return _index
    seen = {}; out = []; dst = set(); others = {}
    counts.clear(); counts.update(found=0, letters=0, copies=0, empty=0, other=0)
    for root in ROOTS:
        for d, dn, fn in os.walk(root):
            dn[:] = sorted((x for x in dn if not x.startswith('.') and x != '__MACOSX' and not x.endswith('.app')),
                           key=lambda x: [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', x)])
            if d.startswith(SETS + os.sep):
                parts = os.path.relpath(d, SETS).split(os.sep)
                for f in sorted(fn):
                    if len(parts) == 2 and f.endswith('.dst'):
                        counts['found'] += 1
                        out.append({'path': os.path.join(d, f), 'name': parts[1], 'folder': parts[0], 'pack': parts[0]})
                continue
            rel = os.path.relpath(d, root)
            folder = os.path.basename(root) if rel == '.' else rel.replace(os.sep, '/')   # one spelling on every computer
            for f in sorted(fn):
                stem, ext = os.path.splitext(f); ext = ext.lower()
                if f.startswith('.') or (ext != '.dst' and ext not in OTHERS):
                    continue
                p = os.path.join(d, f)
                if ext in OTHERS:
                    if letter(stem):
                        continue
                    others.setdefault(stem.lower(), {'path': p, 'name': stem, 'folder': folder, 'pack': pack(folder), 'nodst': ext[1:].upper()})
                    continue
                counts['found'] += 1
                dst.add(stem.lower()); dst.add(re.sub(r' \(\d+\)$', '', stem.lower()))
                try:
                    size = os.path.getsize(p)
                except OSError:
                    size = 0
                if size <= 512:
                    counts['empty'] += 1
                    continue
                fontish = bool(FONTISH.search(folder + '/' + stem)) and 'designs/' not in folder.lower()
                if letter(stem) or (fontish and ('glyph' in stem.lower() or not DECOR.search(stem))):
                    counts['letters'] += 1
                    continue
                if any(filecmp.cmp(p, q, shallow=False) for q in seen.get((f.lower(), size), ())):
                    counts['copies'] += 1
                    continue
                seen.setdefault((f.lower(), size), []).append(p)
                out.append({'path': p, 'name': stem, 'folder': folder, 'pack': 'From your fonts' if fontish else pack(folder)})
    for stem, e in others.items():
        if stem not in dst and re.sub(r' \(\d+\)$', '', stem) not in dst:
            counts['other'] += 1
            out.append(e)
    _index = out
    return out

SIZE = re.compile(r'(?i)\(?\d+(?:\.\d+)?\s*w\s*[x×]\s*\d+(?:\.\d+)?\s*h\)?(?:\s*inches)?|(?<![a-z0-9])\d+(?:\.\d+)?\s*(?:x\s*\d+(?:\.\d+)?\s*(?:inches|inch|in(?![a-z])|")?|(?:inches|inch|in(?![a-z])|"))')
PLAIN = re.compile(r'(?i)^(dst( files?)?|dsts|files?|designs?|\d+ designs?|to-review|copy( \(\d+\))?)?$')

def bare(text):
    """A name or folder with its size taken out, so every size of one design reads the same."""
    return re.sub(r'\s{2,}', ' ', re.sub(r'\(\s*\)', ' ', SIZE.sub(' ', text))).strip(' -_')

def title(e):
    """What to call a design: its file name, or when that is only a size, the folder it came in."""
    parts = [bare(p) for p in e['folder'].split('/')]
    named = [p for p in parts if not PLAIN.match(p)]
    own = bare(e['name'])
    if PLAIN.match(own):
        return (named[-1] if named else e['name']), named
    return own, named

def inches(path):
    """Width and height from the file's own header, without drawing it."""
    with open(path, 'rb') as f:
        head = f.read(512).decode('latin-1')
    v = {k: int(n) for k, n in re.findall(r'([+-][XY]):\s*(\d+)', head)}
    if len(v) < 4:   # no size written in the file: measure its stitches
        x0, y0, x1, y1 = m.box(m.read(path))
        return (x1 - x0) / 254, (y1 - y0) / 254
    return (v['+X'] + v['-X']) / 254, (v['+Y'] + v['-Y']) / 254

def groups(entries):
    """One group per design, holding all the sizes it was bought in."""
    out = {}
    for e in entries:
        name, named = title(e) if not e['path'].startswith(SETS + os.sep) else (e['name'], [e['folder']])
        key = ('/'.join(p for p in named if p != name).lower(), name.lower(), e.get('nodst'))
        out.setdefault(key, {'name': name, 'folder': ' / '.join([p for p in named if p != name][-2:]), 'files': []})['files'].append(e)
    return list(out.values())

def sized(files):
    """The sizes of one design, smallest first, each with a label a person can pick."""
    out = []
    for e in files:
        try:
            w, h = inches(e['path'])
        except (OSError, KeyError, ValueError):
            w = h = 0
        made = ', converted' if '(converted)' in os.path.basename(e['path']) else ''
        out.append({'path': e['path'], 'label': '%.1f x %.1f in%s' % (w, h, made) if w else e['name'], 'w': w, 'h': h})
    out.sort(key=lambda s: (s['w'] * s['h'], s['label']))
    return out

def page(q, draw):
    """A screenful of designs matching the words typed, each with its picture and size."""
    # a ribbon is usually filed as a bow
    words = ['bow' if w in ('ribbon', 'ribbons') else w.rstrip('s') if len(w) > 3 else w for w in q.get('words', '').lower().split()]
    every = index(q.get('fresh', False))
    hits = [e for e in every if all(w in (e['folder'] + '/' + e['name']).lower() for w in words) and q.get('pack') in (None, '', e['pack'])]
    start = max(0, int(q.get('start', 0)))
    hits = groups(hits)
    out = []
    for g in hits[start:start + PAGE]:
        if g['files'][0].get('nodst'):
            out.append({'name': g['name'], 'folder': g['folder'], 'pick': 0, 'sizes': [{'path': g['files'][0]['path'], 'label': g['files'][0]['nodst']}],
                        'error': 'Needs a DST file. This one is %s only.' % g['files'][0]['nodst']})
            continue
        sizes = sized(g['files'])
        pick = min(range(len(sizes)), key=lambda i: abs(max(sizes[i]['w'], sizes[i]['h']) - 5))
        card = {'name': g['name'], 'folder': g['folder'], 'pick': pick, 'sizes': [{'path': s['path'], 'label': s['label']} for s in sizes]}
        try:
            card.update(draw(sizes[pick]['path']))
        except Exception:   # one damaged file never empties the shelf
            card['error'] = 'Cannot read this one.'
        out.append(card)
    packs = {}
    for g in groups(every):
        k = g['files'][0]['pack']; packs[k] = packs.get(k, 0) + 1
    cover = ''
    picked = os.path.join(SETS, os.path.basename(q.get('pack') or ''), 'cover.jpg')
    if q.get('pack') and os.path.isfile(picked):
        with open(picked, 'rb') as f:
            cover = 'data:image/jpeg;base64,' + base64.b64encode(f.read()).decode()
    return {'designs': out, 'total': len(hits), 'start': start, 'packs': sorted(packs), 'packCounts': packs, 'cover': cover}
