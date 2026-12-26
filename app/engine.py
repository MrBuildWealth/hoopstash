#!/usr/bin/python3
"""Answers the page: one JSON request per line in, one JSON reply per line out."""
import os, sys, json, shutil, filecmp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import makename as m
import cutout
import cutfile
import paper
import importer
import shelf
import autoimport

COLOURS = ['#1f6f8b', '#c0392b', '#1d3557', '#2a9d5c', '#e07a1f', '#8e44ad', '#0b8f8f', '#7a4b12', '#111111', '#d6488a', '#5661d8', '#3c7a3c']
_fonts = {}

def font(family, size):
    if (family, size) not in _fonts:
        _fonts[family, size] = m.Font(os.path.join(m.family_dir(family), size))
    return _fonts[family, size]

def sizes(family):
    return sorted((d for d in os.listdir(m.family_dir(family)) if os.path.isdir(os.path.join(m.family_dir(family), d))), key=m.size_key)

def card_size(family):
    """The size nearest 1 inch: fits a home hoop."""
    return min(sizes(family), key=lambda s: abs(m.size_key(s) - 1))

def svg(blocks, only=None, gap=2.5, hoop=None, parts=None, colours=None, fabric=None, thin=False):
    """Picture of the stitches, one colour per step, later steps on top like on the fabric. With parts, each letter and each
    design is its own group (data-r and data-i, or data-e), so the window can move one without touching what is under it."""
    x0, y0, x1, y1 = m.box(blocks)
    w, h = x1 - x0, y1 - y0
    if only is not None:
        x0, y0, x1, y1 = m.box([blocks[only]]) if any(k == 'st' for *_, k in blocks[only]) else (x0, y0, x1, y1)
        w, h = x1 - x0, y1 - y0
    if hoop:   # the hoop drawn round the design, both centred on the same point
        hw, hh = hoop[0] * 127, hoop[1] * 127
        x0, x1, y0, y1 = min(x0, -hw), max(x1, hw), min(y0, -hh), max(y1, hh); w, h = x1 - x0, y1 - y0
    pad = max(w, h) * 0.02 + 4
    least = max(h / 220.0, gap)   # thin out points the screen cannot show
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d" preserveAspectRatio="xMidYMid meet">'
           % (x0 - pad, -y1 - pad, w + 2 * pad, h + 2 * pad)]
    def path(i, b):
        if thin: b = [p for n, p in enumerate(b) if p[2] == 'jump' or (n // 2) % 3 == 0]   # a small picture: a third of the rows
        d = []; last = None; pen = False
        for x, y, k in b:
            if k == 'jump': pen = False; last = (x, y); continue
            if pen and abs(x - last[0]) + abs(y - last[1]) < least: continue
            if not pen:
                sx, sy = last or (x, y)
                d.append('M%d %d' % (sx, -sy)); pen = True
            d.append('L%d %d' % (x, -y)); last = (x, y)
        return ('<path data-n="%d" d="%s" fill="none" stroke="%s" stroke-width="%.1f" stroke-linejoin="round"/>'
                % (i, ''.join(d), shades(colours, i), max(h / 45.0, 3) if only is not None else max(h / 260.0, 1.2)))
    if parts is None:
        out += [path(i, b) for i, b in enumerate(blocks) if only is None or i == only]
    else:   # in sewing order: a layer is drawn when its first colour step comes
        for who, steps in sorted(parts, key=lambda p: min([n for n, b in p[1] if b] or [0])):
            tag = 'data-e="%d"' % who[1] if who[0] == 'e' else 'data-r="%d" data-i="%d"' % who
            under = ''.join('<path class="cloth" data-f="%d" fill-rule="evenodd" fill="none" d="%s"/>'
                            % (layer, ''.join('M' + 'L'.join('%d %d' % (x, -y) for x, y in p) + 'Z' for p in loops)) for layer, loops in (fabric or {}).get(who, []))
            out.append('<g class="layer" %s>%s%s</g>' % (tag, under, ''.join(path(n, b) for n, b in steps if b)))
    if hoop:
        fs = max(h / 40.0, 22)   # lettering for the measurements, sized to the picture
        lw = max(h / 300.0, 1.5)
        out.insert(1, '<g class="hoop" pointer-events="none">'
                   '<rect x="%d" y="%d" width="%d" height="%d" rx="%d" fill="#fffdf8" fill-opacity="0.0" stroke="#9a948a" stroke-width="%.1f" stroke-dasharray="%d %d"/>'
                   '<path d="M%d 0H%d M0 %d V%d" stroke="#d9d4c8" stroke-width="%.1f" stroke-dasharray="20 30"/>'
                   '<text x="0" y="%d" text-anchor="middle" font-size="%d" fill="#8a857c" font-family="-apple-system,sans-serif">%d mm</text>'
                   '<text x="%d" y="0" text-anchor="middle" font-size="%d" fill="#8a857c" font-family="-apple-system,sans-serif" transform="rotate(-90 %d 0)">%d mm</text></g>'
                   % (-hw, -hh, 2 * hw, 2 * hh, 40, lw, 60, 40, -hw, hw, -hh, hh, lw * 0.7, -hh + fs * 1.6, fs, round(hoop[0] * 25.4),
                      -hw + fs * 1.6, fs, -hw + fs * 1.6, round(hoop[1] * 25.4)))
    return ''.join(out) + '</svg>'

HOOPS = [('4 x 4', 3.94, 3.94), ('5 x 7', 5.12, 7.09), ('6 x 10', 6.3, 10.24), ('8 x 12', 7.87, 11.81)]   # inches

def shades(colours, i):
    """The thread colour picked for this step, or the usual one."""
    c = (colours or [])[i] if i < len(colours or []) else None
    return c if c and len(c) == 7 and c[0] == '#' and all(x in '0123456789abcdefABCDEF' for x in c[1:]) else COLOURS[i % len(COLOURS)]

_cloth = {}

def fabric_of(cloth):
    """The fabric shapes under each letter and design, for the picture."""
    out = {}
    for c in cloth:
        key = (c['steps'], tuple(tuple(b) for b in c['letter']), tuple(ch.box for ch in c['channels']))
        if key not in _cloth:
            if len(_cloth) > 400: _cloth.clear()
            _cloth[key] = cutfile.pieces(c['letter'], c['steps'], c['channels'])
        dx, dy = c['shift']
        if 'who' in c:
            out[c['who']] = [(layer, [[(x + dx, y + dy) for x, y in p] for p in loops]) for layer, loops in _cloth[key]]
    return out

def risks(d, blocks, chosen):
    """Things to look at before it is sewn."""
    said = []
    for r in d['rows']:
        if r.get('text', '').strip() and 0 < m.size_key(r.get('size', '2')) < 0.4:
            said.append('\u201c%s\u201d is under half an inch: small letters fill in and are hard to read.' % r['text'].strip())
    x0, y0, x1, y1 = m.box(blocks)
    if chosen:
        room = min(chosen[1] * 127 - max(-x0, x1), chosen[2] * 127 - max(-y0, y1))
        if 0 <= room < 40: said.append('It comes within %.0f mm of the hoop edge: check the frame clears the foot.' % (room / 10))
    n = sum(1 for b in blocks for *_, k in b if k == 'st')
    if n > 60000: said.append('%s stitches is heavy: use a firm backing.' % format(n, ','))
    if len(blocks) > 12: said.append('%d colour stops: matching thread colours would save time.' % len(blocks))
    short = tiny = 0
    for b in blocks:
        for a, c in zip(b, b[1:]):
            if c[2] == 'st':
                short += 1; tiny += abs(a[0] - c[0]) < 5 and abs(a[1] - c[1]) < 5
    if short > 500 and tiny > 0.12 * short: said.append('Many very tiny stitches: thread may bunch or break. Try a bigger size.')
    return ' '.join(said[:3])

def fits(w, h, a, b):
    return (w <= a and h <= b) or (w <= b and h <= a)

def piece(path):
    """One shelf design as stitched blocks. Only a file the shelf lists can be opened."""
    if not ours(path) and path not in {e['path'] for e in shelf.index()}:
        raise ValueError('That design is not on the shelf any more.')
    blocks = m.read(path)
    if not blocks:
        raise ValueError('%s has no stitches in it.' % os.path.basename(path))
    return blocks

def place(ref, add, side, gap, off=(0, 0), spun=0, lift=0.0):
    """Where a design goes beside what is already there (ref: the box of everything before any nudge). Never over it and never resized
    (resizing stitches spoils them). Returns the piece placed, its box before the nudge, and its box after."""
    if not ref:
        add = m.centre(add)
    else:
        bx0, by0, bx1, by1 = ref; x0, y0, x1, y1 = m.box(add)
        g = max(int(gap * 254), 25)
        dx, dy = (bx0 + bx1 - x0 - x1) // 2, (by0 + by1 - y0 - y1) // 2
        if side == 'left': dx = bx0 - g - x1
        elif side == 'right': dx = bx1 + g - x0
        elif side == 'above': dy = by1 + g - y0
        elif side == 'under the words': dy += int(lift * (y1 - y0))
        else: dy = by0 - g - y1
        add = [[(x + dx, y + dy, k) for x, y, k in b] for b in add]
    held = m.box(add)   # taken before turning or nudging, so neither one shifts anything else
    add = m.turn(add, spun, (held[0] + held[2]) / 2, (held[1] + held[3]) / 2)
    add = [[(x + off[0], y + off[1], k) for x, y, k in b] for b in add]
    return add, held, m.box(add)

CACHE = os.path.join(m.MINE, 'cache', 'thumbs')

def _stamp(path):
    st = os.stat(path)
    import hashlib
    return '%s-%x-%x' % (hashlib.md5(path.encode()).hexdigest()[:12], int(st.st_mtime), st.st_size)

def thumb(path):
    """The picture, size and step count of one design. Kept on disk after the first drawing, so the shelf opens fast the next time."""
    try:
        key = os.path.join(CACHE, _stamp(path) + '.json')
        return json.load(open(key, encoding='utf-8'))
    except (OSError, ValueError):
        key = None
    blocks = m.read(path)
    x0, y0, x1, y1 = m.box(blocks)
    out = {'svg': svg(blocks, gap=6), 'size': '%.1f x %.1f in' % ((x1 - x0) / 254, (y1 - y0) / 254), 'steps': len(blocks)}
    try:
        os.makedirs(CACHE, exist_ok=True)
        key = os.path.join(CACHE, _stamp(path) + '.json')
        tmp = key + '.%d' % os.getpid()
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(out, f)
        os.replace(tmp, key)
    except OSError:
        pass
    return out

_warming = False
def warm():
    """Draw every shelf design once in the background, so by the time anyone scrolls to it the picture is already there."""
    global _warming
    if _warming: return
    _warming = True
    import threading, time
    def run():
        time.sleep(0.5)
        try:
            for g in shelf.groups(shelf.index()):
                files = g['files']
                if files[0].get('nodst'): continue
                try:
                    sizes_ = shelf.sized(files)
                    pick = min(range(len(sizes_)), key=lambda i: abs(max(sizes_[i]['w'], sizes_[i]['h']) - 5))
                    thumb(sizes_[pick]['path'])
                except Exception:
                    pass
                time.sleep(0.01)   # leave the window room to answer
        except Exception:
            pass
    threading.Thread(target=run, daemon=True).start()

SIDES = ['right', 'left', 'above', 'below']

def hoop_of(d):
    """The hoop the person chose, as (name, width, height) in inches, in the way it is drawn. From millimetres when given, else a named one."""
    mm = d.get('hoopMM')
    if mm and float(mm[0]) > 0 and float(mm[1]) > 0:
        return ('%g x %g mm' % (float(mm[0]), float(mm[1])), float(mm[0]) / 25.4, float(mm[1]) / 25.4)
    return next((x for x in HOOPS if x[0] == (d.get('hoop') or '')), None)

def layout(q):
    d = q['design']
    worded = any(r.get('text', '').strip() for r in d['rows'])
    extras = d.get('extras') or []
    marks = []; ref = []; dmarks = []; borrowed = []; over = []; tops = []; trimmed = []; cloth = []; parts = []
    if worded or not extras:
        blocks, counts, short = m.design(d['rows'], d.get('align', 'center'), d.get('gap', 0.25), font, marks, ref, borrowed, over, tops, cloth, parts)
    else:
        blocks, counts, short = [], [], []
    box = tuple(ref) if ref else None
    # words set on top with nothing else typed go on the first design itself, not beside it
    said = [r for r in d['rows'] if r.get('text', '').strip()]
    base = bool(tops) and all(r.get('over') for r in said)
    channels = [(t['r'], cutout.channel([l for _, l in t['letters']], t['gap'])) for t in tops
                if t['cut'] and any(k == 'st' for _, l in t['letters'] for b in l for _, _, k in b)] if extras else []
    for i, e in enumerate(extras):
        blocks_before = blocks
        pc = piece(e['path'])
        if e.get('flip'): pc = [[(-x, y, k) for x, y, k in b] for b in pc]   # mirrored, for a matching pair
        under = base and i == 0
        add, held, real = place(box, pc, 'under the words' if under else e.get('side') or SIDES[i % 4], float(d.get('gap', 0.25)),
                                (int(float(e.get('dx', 0)) * 254), int(float(e.get('dy', 0)) * 254)),
                                float(e.get('turn') or 0), 0.5 - m.ACROSS.get(said[0].get('at'), 0.5) if under else 0.0)
        cloth.append({'group': e.get('name') or 'Design', 'who': ('e', i), 'letter': add, 'steps': len(add), 'channels': [c for _, c in channels], 'shift': (0, 0)})
        for r, channel in channels:
            was = add; add = channel.cut(add, len(add))
            if add != was:
                add = [b for b in add if b]; trimmed.append((r, e.get('name') or 'Design'))
        parts.append((('e', i), [(len(blocks_before) + n, b) for n, b in enumerate(add)]))
        blocks = blocks_before + add
        box = held if box is None else (min(box[0], held[0]), min(box[1], held[1]), max(box[2], held[2]), max(box[3], held[3]))
        dmarks.append({'e': i, 'name': e.get('name') or 'Design', 'box': real})
    for t in tops:   # words set on top sew after everything they cross
        for f in dict.fromkeys(f for f, _ in t['letters']):
            some = [(l, (t['r'], j)) for j, (fam, l) in enumerate(t['letters']) if fam == f]
            b, grouped = m.merge([l for l, _ in some])
            parts += m.layered(some, grouped, len(blocks))
            blocks = blocks + b; counts.append((f, len(b), grouped))
    # the whole design is centred on where everything sat before anything was dragged, so dragging never shifts the rest
    mx = (box[0] + box[2]) // 2 if box else 0; my = (box[1] + box[3]) // 2 if box else 0
    blocks = [[(x - mx, y - my, k) for x, y, k in b] for b in blocks]
    parts = [(who, [(n, [(x - mx, y - my, k) for x, y, k in b]) for n, b in steps]) for who, steps in parts]
    for c in cloth:
        c['shift'] = (c['shift'][0] - mx, c['shift'][1] - my)
    shift = lambda t: (t[0] - mx, t[1] - my, t[2] - mx, t[3] - my)
    marks = [dict(f, box=shift(f['box'])) for f in marks]; dmarks = [dict(f, box=shift(f['box'])) for f in dmarks]
    x0, y0, x1, y1 = m.box(blocks); w, h = (x1 - x0) / 254, (y1 - y0) / 254
    n = len(blocks)
    steps = '1 colour step: the machine never stops' if n == 1 else '%d colour steps: the machine stops %d time%s' % (n, n - 1, '' if n == 2 else 's')
    if len(counts) > 1:
        steps += ' (' + ', '.join('%s %d' % (f, c) for f, c, _ in counts) + ')'
    if any(not g for *_, g in counts):
        steps += '. Some letters in this font are built differently, so it sews letter by letter'
    if short:
        steps += '. CHECK: %s %s fewer steps than the rest of its font' % (', '.join(dict.fromkeys(short)), 'has' if len(set(short)) == 1 else 'have')
    chosen = hoop_of(d)
    # where the design really sits against the hoop, centred as drawn: nothing may cross the edge
    ox0, oy0, ox1, oy1 = x0 / 254, y0 / 254, x1 / 254, y1 / 254
    inside = lambda hp: -hp[1] / 2 - 0.005 <= ox0 and ox1 <= hp[1] / 2 + 0.005 and -hp[2] / 2 - 0.005 <= oy0 and oy1 <= hp[2] / 2 + 0.005
    smallest = next((name for name, a, b in HOOPS if fits(w, h, a, b)), None)
    warn = ''
    mmsay = lambda v: '%d' % round(v * 25.4)
    if chosen and not inside(chosen):
        if w <= chosen[1] + 0.005 and h <= chosen[2] + 0.005:
            warn = ('The design is %s x %s mm and the hoop is %s x %s mm. It fits, but part of it is past the edge: drag it back in.'
                    % (mmsay(w), mmsay(h), mmsay(chosen[1]), mmsay(chosen[2])))
        elif w <= chosen[2] + 0.005 and h <= chosen[1] + 0.005:
            warn = 'The design is %s x %s mm. It fits your %s x %s mm hoop turned sideways: press Turn.' % (mmsay(w), mmsay(h), mmsay(chosen[1]), mmsay(chosen[2]))
        else:
            warn = 'The design is %s x %s mm, bigger than your %s x %s mm hoop. %s' % (mmsay(w), mmsay(h), mmsay(chosen[1]), mmsay(chosen[2]),
                                                                                          too_big(d, chosen))
    elif not chosen and not smallest:
        warn = 'Bigger than an 8 x 12 hoop. %s' % too_big(d, HOOPS[-1])
    dims = '%s x %s mm  (%.1f x %.1f in)' % (mmsay(w), mmsay(h), w, h) + ('' if warn or not chosen else ', fits your hoop')
    stitches = sum(1 for b in blocks for *_, k in b if k == 'st')
    minutes = max(1, round(stitches / 650.0 + (n - 1) * 0.5))
    stats = '%s stitches, about %d minute%s on the machine' % (format(stitches, ','), minutes, '' if minutes == 1 else 's')
    return blocks, {'marks': [{'r': f['r'], 'i': f['i'], 'c': f['c'], 'moved': f['moved'], 'x0': f['box'][0], 'y0': -f['box'][3],
                               'x1': f['box'][2], 'y1': -f['box'][1]} for f in marks],
                    'dmarks': [{'e': f['e'], 'name': f['name'], 'x0': f['box'][0], 'y0': -f['box'][3], 'x1': f['box'][2], 'y1': -f['box'][1]} for f in dmarks],
                    'stats': stats, 'care': ' '.join(x for x in (loans(borrowed), bent(d['rows']), on_top(d['rows'], over), trims(d['rows'], trimmed, over), crowded(marks, over), small(marks)) if x), 'borrowed': borrowed, 'hoopSize': [chosen[1], chosen[2]] if chosen else None,
                    'missing': sorted({b['c'] for b in borrowed if not b['lender']}),
                    'cloth': cloth, 'parts': parts, 'risk': risks(d, blocks, chosen),
                    'dims': dims, 'steps': steps, 'warn': warn, 'count': n, 'w': round(w, 2), 'h': round(h, 2),
                    'fit': bool(warn) and 'drag it back' not in warn and 'press Turn' not in warn and not q.get('probe') and fitted(d) is not None}

def bent(rows):
    """Cursive is the one case where a curve reshapes stitches, so say so."""
    if any(r.get('curve') and r.get('family') in m.SCRIPT and r.get('text', '').strip() for r in rows):
        return 'Curving cursive bends the letters to keep them joined, so those stitches stretch a little. Test sew it.'
    return ''

def loans(borrowed):
    """Plain words for characters a font does not have: where they came from, or that they are left out."""
    said = []
    for b in borrowed:
        if b['lender']:
            said.append('%s has no %s, so that one is borrowed from %s. To pick its font yourself, give it its own box.' % (b['family'], b['c'], b['lender']))
        else:
            said.append('None of your %sfonts has %s, so it is left out.' % ('3D puff ' if m.kinds().get(b['family'], ('', False))[1] else '', b['c']))
    return ' '.join(dict.fromkeys(said))

def small(marks):
    """Plain words when a row's letters are too small to sew cleanly."""
    rows = {}
    for f in marks:
        if f['c'].isalnum(): rows[f['r']] = max(rows.get(f['r'], 0), f['box'][3] - f['box'][1])
    tiny = ['row %d (%d mm tall)' % (r + 1, round(h / 10)) for r, h in sorted(rows.items()) if h < 60]
    return ('Letters in %s are under 6 mm. That small, stitches crowd and the letters sew fuzzy: go up a size.' % ', '.join(tiny)) if tiny else ''

def on_top(rows, over):
    """Plain words for what is sewn over what."""
    said = [('\u201c%s\u201d is cut away round \u201c%s\u201d, which sews last.' if (rows[a].get('over') or rows[a].get('onto')) and rows[a].get('cut', True) is not False
             else '\u201c%s\u201d sews before \u201c%s\u201d, which goes on top of it.') % (rows[b]['text'].strip(), rows[a]['text'].strip()) for a, b in dict.fromkeys(over)]
    return ' '.join(said[:3])

def trims(rows, trimmed, over):
    """Plain words for designs cut away round a word, and for puff that a cut would open."""
    said = ['%s is cut away round \u201c%s\u201d, which sews last.' % (name, rows[r]['text'].strip()) for r, name in dict.fromkeys(trimmed)]
    puff = [rows[b]['family'] for a, b in over if (rows[a].get('over') or rows[a].get('onto')) and rows[a].get('cut', True) is not False and m.kinds().get(rows[b]['family'], ('', False))[1]]
    if puff: said.append('%s is 3D puff: where it is cut, the foam shows. A flat font cuts cleaner.' % puff[0])
    return ' '.join(said[:3])

def crowded(marks, over=()):
    """Plain words when a letter that was moved now sits on top of another one. Joined script letters overlap on purpose, so they are left alone."""
    said = []
    for i, a in enumerate(marks):
        for b in marks[i + 1:]:
            if a['r'] == b['r'] and (not (a['moved'] or b['moved']) or a['script']): continue   # two different boxes are always checked
            if (a['r'], b['r']) in over or (b['r'], a['r']) in over: continue   # meant to sit on top
            ow = min(a['box'][2], b['box'][2]) - max(a['box'][0], b['box'][0]); oh = min(a['box'][3], b['box'][3]) - max(a['box'][1], b['box'][1])
            if ow <= 0 or oh <= 0: continue
            small = min((a['box'][2] - a['box'][0]) * (a['box'][3] - a['box'][1]), (b['box'][2] - b['box'][0]) * (b['box'][3] - b['box'][1]))
            if small and ow * oh / small > 0.2:
                said.append('%s and %s' % (a['c'], b['c']))
    return ('Check the stitching where %s now touch. Letters sewn on top of each other can pucker or break a needle.' % ', '.join(said[:4])) if said else ''

def span(blocks):
    x0, y0, x1, y1 = m.box(blocks)
    return (x1 - x0) / 254, (y1 - y0) / 254

def pieces(d):
    """Each thing in the design with its own width and height: ('words', None) and (design name, index)."""
    out = []
    if any(r.get('text', '').strip() for r in d['rows']):
        out.append(('The words', None, span(m.design(d['rows'], d.get('align', 'center'), d.get('gap', 0.25), font)[0])))
    for i, e in enumerate(d.get('extras') or []):
        out.append((e.get('name') or 'The design', i, span(m.turn(piece(e['path']), float(e.get('turn') or 0), 0, 0))))
    return out

def too_big(d, hoop):
    every = pieces(d)
    over = [(n, s) for n, _, s in every if not fits(s[0], s[1], hoop[1], hoop[2])]
    if over:
        return ' '.join('%s: %.1f x %.1f in on its own.' % (n, s[0], s[1]) for n, s in over)
    return 'Each piece fits on its own. Put a design above or below instead of beside, or use smaller sizes.'

def smaller(d):
    """The same design with the biggest piece that can go down a size moved down one, or None."""
    for _, i, _s in sorted(pieces(d), key=lambda p: -max(p[2])):
        if i is None:
            rows = []; changed = False
            for r in d['rows']:
                have = sizes(r['family']) if r.get('text', '').strip() else []
                at = have.index(r['size']) if r.get('size') in have else 0
                changed = changed or at > 0
                rows.append(dict(r, size=have[at - 1]) if at > 0 else r)
            if changed:
                return dict(d, rows=rows)
        else:
            e = d['extras'][i]; order = [s['path'] for s in e.get('sizes') or []]
            at = order.index(e['path']) if e['path'] in order else 0
            if at > 0:
                extras = list(d['extras']); extras[i] = dict(e, path=order[at - 1])
                return dict(d, extras=extras)
    return None

def fitted(d):
    """The design stepped down through the sizes that were actually bought until it fits, or None. Never stretched."""
    for _ in range(60):
        d = smaller(d)
        if d is None:
            return None
        said = layout({'design': d, 'probe': True})[1]['warn']
        if not said or 'drag it back' in said or 'press Turn' in said:
            return d

def fit(q):
    d = fitted(q['design'])
    if d is None:
        raise ValueError('Even the smallest sizes do not fit. Take a design off or put one above or below.')
    return {'rows': [r.get('size') for r in d['rows']], 'extras': [e['path'] for e in d.get('extras') or []]}

def words(n):
    if n == 1: return '1 step: sews straight through'
    if n == 2: return '2 steps: the machine stops once'
    if n == 3: return '3 steps: placement, tack down, satin'
    return '%d steps: the machine stops %d times' % (n, n - 1)

def sample_for(f, chars):
    for s in ('Abc', '123', 'ABC', 'abc'):
        if all(c in chars or c.swapcase() in chars for c in s): return s
    return ''.join(sorted(c for c in chars if c.isalnum())[:3] or sorted(chars)[:3])

def card(f, note=''):
    """Everything the window needs to show one font."""
    size = card_size(f); fnt = font(f, size)
    sample = sample_for(f, fnt.h)
    blocks, _ = m.build(sample, fnt, f in m.SCRIPT, m.SWASH.get(f, 0))
    one, _ = m.build(sample[0], fnt, f in m.SCRIPT)
    letters = sorted(c for c in fnt.h if c.isalpha())
    only = ('Numbers only' if not letters else 'Only ' + ' '.join(letters).upper() if len({c.lower() for c in letters}) < 20 else '')
    return {'family': f, 'only': only, 'sizes': sizes(f), 'sample': sample, 'svg': svg(blocks), 'steps': fnt.steps, 'words': words(fnt.steps),
            'parts': [svg(one, only=i) for i in range(len(one))], 'note': note}

# ---- fonts the person adds
def _state():
    try: return json.load(open(os.path.join(m.MINE, 'state.json'), encoding='utf-8'))
    except (OSError, ValueError): return {'hidden': []}

def _save_state(st):
    os.makedirs(m.MINE, exist_ok=True)
    tmp = os.path.join(m.MINE, 'state.json.new')
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(st, f)
    os.replace(tmp, os.path.join(m.MINE, 'state.json'))

def mine():
    out = []
    root = os.path.join(m.MINE, 'fonts')
    for f in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        try:
            c = json.load(open(os.path.join(root, f, 'card.json'), encoding='utf-8')); c['mine'] = True; out.append(c)
        except (OSError, ValueError): pass
    return {'cards': out, 'hidden': _state().get('hidden', []), 'chars': {f: m.chars_of(f) for f in m.families()}}

_scans = {}
def taken():
    root = os.path.join(m.MINE, 'fonts')
    return {n.lower() for d in (root, m.FONTS) if os.path.isdir(d) for n in os.listdir(d)}

def free_name(name, also=()):
    base = name; i = 2; used = taken() | {a.lower() for a in also}
    while name.lower() in used: name = '%s %d' % (base, i); i += 1
    return name

def chars_in_words(chars):
    up = sorted(c for c in chars if c.isupper()); low = sorted(c for c in chars if c.islower()); dig = sorted(c for c in chars if c.isdigit())
    rest = [c for c in sorted(chars) if not c.isalnum() and not '\ue000' <= c < '\uf000']
    say = []
    for found, full, name in ((up, 26, 'capitals A-Z'), (low, 26, 'small letters a-z'), (dig, 10, 'numbers 0-9')):
        if len(found) == full: say.append(name)
        elif found: say.append('%s only: %s' % (name.rsplit(' ', 1)[0], ' '.join(found)))
    if rest: say.append('symbols ' + ' '.join(rest))
    return ', '.join(say)

def inspect(path):
    fonts, seen, other = importer.scan(path)
    if not fonts: raise ValueError(importer.why_nothing(seen, other))
    _scans.clear(); _scans[path] = fonts
    out = []; names = []
    for key, f in fonts.items():
        chars = set().union(*f['glyphs'].values())
        size = min(f['glyphs'], key=lambda s: abs((s or 2) - 2))
        g = f['glyphs'][size]
        import tempfile, shutil
        tmp = tempfile.mkdtemp(prefix='makename-')
        try:
            for c in sample_for('', g):
                if c in g or c.swapcase() in g:
                    cc = c if c in g else c.swapcase()
                    with open(os.path.join(tmp, '%04X.dst' % ord(cc)), 'wb') as fh: fh.write(g[cc])
            blocks, _ = m.build(sample_for('', g), m.Font(tmp), False)
            pic = svg(blocks)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        name = free_name(f['title'], names); names.append(name)
        listed = sorted(s for s in f['glyphs'] if s)
        out.append({'key': key, 'name': name, 'svg': pic, 'found': chars_in_words(chars), 'count': len(chars),
                    'sizes': ', '.join('%g in' % s for s in listed) or 'one size'})
    extra = ''
    if other: extra = 'It also has %s files. Only the DST ones are used.' % ', '.join(sorted(other))
    return {'fonts': out, 'extra': extra, 'path': path}

def add(path, picks):
    fonts = _scans.get(path) or importer.scan(path)[0]
    done = []
    for p in picks:
        name = free_name(importer.clean_name(p['name']) or fonts[p['key']]['title'])
        dest = os.path.join(m.MINE, 'fonts', name); os.makedirs(dest)
        importer.install(fonts[p['key']], dest)
        with open(os.path.join(dest, 'font.json'), 'w', encoding='utf-8') as fh: json.dump({'joined': bool(p.get('joined')), 'from': path}, fh)
        if p.get('joined'): m.SCRIPT.add(name)
        for s in sizes(name):
            d = os.path.join(dest, s)
            with open(os.path.join(d, 'metrics.json'), 'w', encoding='utf-8') as fh: json.dump(m.measure(d), fh)
        c = card(name, 'Added by you.')
        with open(os.path.join(dest, 'card.json'), 'w', encoding='utf-8') as fh: json.dump(c, fh)
        done.append(name)
    m._kinds.clear()
    return {'added': done}

def hide(family, hidden):
    st = _state(); h = set(st.get('hidden', []))
    h.add(family) if hidden else h.discard(family)
    st['hidden'] = sorted(h); _save_state(st)
    return mine()

def ideas(q):
    """The same words and designs arranged every sensible way, the ones that fit the hoop first. Rules, not guesses."""
    d = q['design']; ex = [dict(e, dx=0, dy=0) for e in d.get('extras') or []]
    rows = [dict(r, shift={'dx': 0, 'dy': 0}) for r in d['rows']]
    worded = any(r.get('text', '').strip() for r in rows)
    tries = []
    def add(label, extras=None, rows_=None):
        tries.append((label, dict(d, extras=ex if extras is None else extras, rows=rows if rows_ is None else rows_)))
    if ex and worded:
        first = ex[0]; rest = ex[1:]
        for side, label in (('left', 'Design on the left'), ('right', 'Design on the right'), ('above', 'Design above'), ('below', 'Design below')):
            add(label, [dict(first, side=side, flip=False)] + rest)
        if len(ex) == 1:
            add('A matching pair, one each side', [dict(first, side='left', flip=False), dict(first, side='right', flip=True)])
            add('Above and below', [dict(first, side='above', flip=False), dict(first, side='below', flip=False)])
        else:
            add('One each side', [dict(ex[0], side='left'), dict(ex[1], side='right')] + ex[2:])
            add('One above, one below', [dict(ex[0], side='above'), dict(ex[1], side='below')] + ex[2:])
    elif len(ex) > 1:
        add('Side by side', [dict(e, side='right') for e in ex])
        add('Stacked', [dict(e, side='below') for e in ex])
    live = [i for i, r in enumerate(rows) if r.get('text', '').strip()]
    if len(live) > 1:
        add('All on one line', rows_=[dict(r, beside=i != live[0], over=False) for i, r in enumerate(rows)])
        add('One under the other', rows_=[dict(r, beside=False, over=False) for r in rows])
        add('Written over the top', rows_=[dict(r, beside=False, over=i == live[-1], at='middle') for i, r in enumerate(rows)])
        add('Written across the bottom', rows_=[dict(r, beside=False, over=i == live[-1], at='bottom') for i, r in enumerate(rows)])
    if worded:
        add('Arched', rows_=[dict(r, curve=45) if i == live[0] else r for i, r in enumerate(rows)])
        if len(live) > 1:
            add('Arch over, smile under', rows_=[dict(r, curve=45) if i == live[0] else dict(r, curve=-45) if i == live[-1] else r for i, r in enumerate(rows)])
        add('Straight', rows_=[dict(r, curve=0) for r in rows])
    out = []
    for label, dv in tries[:12]:
        try:
            blocks, reply = layout({'design': dv, 'probe': True}); note = ''
            if reply['warn']:   # too big as it stands: step down through the sizes that were bought until it fits
                less = fitted(dv)
                if less is not None:
                    dv = less; blocks, reply = layout({'design': dv, 'probe': True}); note = 'smaller sizes'
        except Exception:
            continue
        out.append({'label': label, 'svg': svg(blocks, gap=8, hoop=reply['hoopSize']), 'fits': not reply['warn'], 'note': note, 'turn': 'press Turn' in (reply['warn'] or ''),
                    'say': reply['dims'].split('  ')[0], 'extras': dv.get('extras') or [], 'rows': dv['rows']})
    out.sort(key=lambda o: not o['fits'])
    return {'ideas': out}

def recent(out=None):
    """Designs saved here, newest first, that can be opened and changed again."""
    root = out or m.OUT
    found = []
    for f in (os.listdir(root) if os.path.isdir(root) else []):
        if f.endswith('.make.json'):
            p = os.path.join(root, f)
            try:
                d = json.load(open(p, encoding='utf-8')); found.append({'path': p, 'text': d.get('text', ''), 'tail': d.get('tail', ''), 'when': os.path.getmtime(p), 'sewn': d.get('sewn'), 'colors': d.get('design', {}).get('colors')})
            except (OSError, ValueError):
                pass
    found.sort(key=lambda x: -x['when'])
    for x in found[:60]:
        try:
            x['svg'] = svg(m.read(x['path'][:-10] + '.dst'), gap=14, colours=x.pop('colors', None), thin=True)
        except Exception:
            x['svg'] = ''
    return {'saved': found[:60]}

def mark(path, sewn, out=None):
    d = dict(opened(path, out)); whole = json.load(open(path, encoding='utf-8'))
    whole['sewn'] = sewn if sewn in ('good', 'bad') else None
    mtime = os.path.getmtime(path)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(whole, fh)
    os.utime(path, (mtime, mtime))
    return recent(out)

def paper_for(q):
    blocks, reply = layout(q)
    folder = os.path.join(q.get('out') or m.OUT, 'Print'); os.makedirs(folder, exist_ok=True)
    text = ' '.join(r['text'].strip() for r in q['design']['rows'] if r.get('text', '').strip()) or 'Design'
    safe = ''.join(c for c in text if c not in '/\\:*?"<>|' and ord(c) >= 32).strip('. ')[:60] or 'Design'
    path = os.path.join(folder, safe + ' - print.pdf'); n = 2
    while os.path.exists(path):   # an earlier page is never written over
        path = os.path.join(folder, '%s - print %d.pdf' % (safe, n)); n += 1
    paper.sheet(path, text, [reply['dims'], reply['stats'], reply['steps']], blocks,
                [shades(q['design'].get('colors'), i) for i in range(len(blocks))], q.get('brand', ''), q.get('logoJpg'))
    return {'path': path}

def opened(path, out=None):
    if not path.endswith('.make.json') or os.path.dirname(os.path.abspath(path)) != os.path.abspath(out or m.OUT):
        raise ValueError('That is not one of your saved designs.')
    return {'design': json.load(open(path, encoding='utf-8'))['design']}

def ours(path):
    """True for a file Hoopstash itself put down: one opened by hand, or one dropped in."""
    real = os.path.realpath(path)
    return real.endswith(('.dst', '.DST')) and any(real.startswith(os.path.realpath(f) + os.sep) for f in (os.path.join(m.MINE, 'designs', 'Added'), os.path.join(m.OUT, 'Digitized')))

def bring(path):
    """One DST the person handed over. Hoopstash keeps a copy of its own; the file they dropped is not touched."""
    if not path.lower().endswith('.dst') or not m.read(path):
        raise ValueError('That is not a DST file with stitches in it.')
    folder = os.path.join(m.MINE, 'designs', 'Added'); os.makedirs(folder, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0]; to = os.path.join(folder, stem + '.dst'); n = 2
    while os.path.exists(to) and not filecmp.cmp(path, to, shallow=False):
        to = os.path.join(folder, '%s %d.dst' % (stem, n)); n += 1
    if not os.path.exists(to):
        shutil.copyfile(path, to)
    return arrived(to)

def arrived(path):
    """A file that just came in: hand back its card, ready to put on the board."""
    if not ours(path) or not os.path.isfile(path):
        raise ValueError('That file did not arrive.')
    shelf.index(True)
    name = os.path.splitext(os.path.basename(path))[0]
    w, h = shelf.inches(path)
    return {'design': {'path': path, 'name': name, 'sizes': [{'label': '%.1f x %.1f in' % (w, h), 'path': path}]}}

def handle(q):
    if q['cmd'] == 'shelf': warm(); return shelf.page(q, thumb)
    if q['cmd'] == 'fit': return fit(q)
    if q['cmd'] == 'mine': warm(); return mine()
    if q['cmd'] == 'recent': return recent(q.get('out'))
    if q['cmd'] == 'ideas': return ideas(q)
    if q['cmd'] == 'incoming': return autoimport.poll()
    if q['cmd'] == 'mark': return mark(q['path'], q.get('sewn'), q.get('out'))
    if q['cmd'] == 'paper': return paper_for(q)
    if q['cmd'] == 'open': return opened(q['path'], q.get('out'))
    if q['cmd'] == 'hide': return hide(q['family'], q['hidden'])
    if q['cmd'] == 'inspect': return inspect(q['path'])
    if q['cmd'] == 'add':
        reply = add(q['path'], q['picks']); reply.update(mine()); return reply
    if q['cmd'] in ('design', 'save'):
        blocks, reply = layout(q)
        cloth = reply.pop('cloth'); parts = reply.pop('parts')
        if q['cmd'] == 'design':
            reply['svg'] = svg(blocks, hoop=reply['hoopSize'], parts=parts, colours=q['design'].get('colors'),
                               fabric=fabric_of(cloth) if q['design'].get('fabric') else None)
        else:
            rows = [r for r in q['design']['rows'] if r.get('text', '').strip()]
            text = ' '.join(r['text'].strip() for r in rows)
            fams = list(dict.fromkeys(r['family'] for r in rows))
            extras = q['design'].get('extras') or []
            if not rows:
                text = os.path.splitext(os.path.basename(extras[0]['path']))[0]
                tail = 'design' if len(extras) == 1 else '%d designs' % len(extras)
            else:
                said = fams[0] if len(fams) == 1 else '%d fonts' % len(fams)
                high = 1 + sum(1 for r in rows[1:] if not (r.get('beside') or r.get('over')))
                tail = ('%s - %s' % (said, rows[0]['size'])) if high == 1 else ('%s - %d rows' % (said, high))
                if extras: tail += ' with %d design%s' % (len(extras), '' if len(extras) == 1 else 's')
            reply['path'] = m.save(blocks, text, tail, q.get('out') or m.OUT)
            try:   # the design itself, beside the file, so it can be opened again and changed later
                with open(reply['path'][:-4] + '.make.json', 'w', encoding='utf-8') as fh:
                    json.dump({'text': text, 'tail': tail, 'design': {k: v for k, v in q['design'].items() if k != 'showHoop'}}, fh)
            except OSError:
                pass
            try:   # the fabric shapes for a cutting machine, beside the file
                cut = cutfile.draw(cloth)
                if cut:
                    with open(reply['path'][:-4] + ' - cut.svg', 'x', encoding='utf-8') as fh:
                        fh.write(cut[0])
                    reply['cut'] = {'path': reply['path'][:-4] + ' - cut.svg', 'w': round(cut[1] / 25.4, 2), 'h': round(cut[2] / 25.4, 2), 'fabrics': cut[3], 'pieces': cut[4]}
            except Exception as e:   # the stitch file is saved whatever happens to the cut file
                sys.stderr.write('cut file: %r\n' % e)
                reply['cutError'] = True
        return reply
    family = q['family']
    size = q.get('size') or card_size(family)
    lines = [' '.join(t.split()) for t in q['text'].split('\n')]
    lines = [t for t in lines if t]
    if len(lines) > 1:   # one row per line typed, so the card shows the same rows the design will have
        rows = [{'text': t, 'family': family, 'size': size, 'spacing': 0, 'curve': 0} for t in lines]
        blocks, counts, _ = m.design(rows, 'center', 0.25, font)
        return {'svg': svg(blocks), 'note': '%d rows' % len(lines), 'steps': len(blocks)}
    text = lines[0] if lines else ''
    blocks, note = m.build(text, font(family, size), family in m.SCRIPT, m.SWASH.get(family, 0))
    return {'svg': svg(blocks), 'note': note, 'steps': len(blocks)}

def main():
    for line in sys.stdin:
        q = {}
        try:
            q = json.loads(line)
            here = {'bring': bring, 'arrived': arrived}.get(q.get('cmd'))
            reply = here(q['path']) if here else handle(q)
        except ValueError as e:
            reply = {'error': str(e)}
        except Exception as e:   # the window must always get an answer
            reply = {'error': 'Something went wrong: %s' % e}
        reply.update(id=q.get('id'), cmd=q.get('cmd'))
        for k in ('family', 'size', 'text'):
            if k in q: reply[k] = q[k]
        print(json.dumps(reply), flush=True)

if __name__ == '__main__':
    main()
