#!/usr/bin/python3
"""Hoopstash: build one DST from letter DSTs, keeping every step."""
import os, sys, json, math, statistics, collections
import cutout

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, 'fonts')   # fonts/<family>/<size>/<codepoint hex>.dst
def documents():
    """The Documents folder the person actually sees. Windows may have moved it into OneDrive."""
    if os.name == 'nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
                return os.path.expandvars(winreg.QueryValueEx(k, 'Personal')[0])
        except OSError:
            pass
    return os.path.join(os.path.expanduser('~'), 'Documents')

OUT = os.path.join(documents(), 'Hoopstash')
# fonts added in the app live here, so they stay after a restart and after the app is updated
MINE = os.environ.get('HOOPSTASH_HOME') or os.path.join(os.path.expanduser('~'), '.hoopstash')

def family_dir(family):
    own = os.path.join(MINE, 'fonts', family)
    return own if os.path.isdir(own) else os.path.join(FONTS, family)

def decode(b0, b1, b2):
    x = y = 0
    for byte, vals in ((b0, ((1,1,0),(2,-1,0),(4,9,0),(8,-9,0),(128,0,1),(64,0,-1),(32,0,9),(16,0,-9))),
                       (b1, ((1,3,0),(2,-3,0),(4,27,0),(8,-27,0),(128,0,3),(64,0,-3),(32,0,27),(16,0,-27))),
                       (b2, ((4,81,0),(8,-81,0),(32,0,81),(16,0,-81)))):
        for bit, dx, dy in vals:
            if byte & bit:
                x += dx; y += dy
    return x, y

def encode(dx, dy, kind):
    b = [0, 0, 3]
    for axis, v in (('x', dx), ('y', dy)):
        for w, bi, pos, neg in ((81,2,4,8),(27,1,4,8),(9,0,4,8),(3,1,1,2),(1,0,1,2)):
            if axis == 'y':
                pos, neg = {4: (32, 16), 1: (128, 64)}[pos]
            if v > w // 2:
                b[bi] |= pos; v -= w
            elif v < -(w // 2):
                b[bi] |= neg; v += w
        assert v == 0
    if kind == 'jump': b[2] |= 0x80
    elif kind == 'stop': b[2] |= 0xC0
    return bytes(b)

def read(p):
    d = open(p, 'rb').read()[512:]; x = y = 0; blocks = [[]]
    for i in range(0, len(d) - 2, 3):
        b0, b1, b2 = d[i:i+3]
        if b2 == 0xF3: break
        dx, dy = decode(b0, b1, b2); x += dx; y += dy
        if b2 & 0xC3 == 0xC3: blocks.append([])
        else: blocks[-1].append((x, y, 'jump' if b2 & 0x80 else 'st'))
    return [b for b in blocks if any(k == 'st' for *_, k in b)]

def box(blocks):
    pts = [(x, y) for b in blocks for x, y, k in b if k == 'st']
    xs, ys = zip(*pts)
    return min(xs), min(ys), max(xs), max(ys)

def write(path, blocks, label):
    out = bytearray(); cx = cy = 0; n = 0
    def move(x, y, kind):
        nonlocal cx, cy, n
        while True:
            dx = max(-121, min(121, x - cx)); dy = max(-121, min(121, y - cy))
            last = (cx + dx, cy + dy) == (x, y)
            out.extend(encode(dx, dy, kind if last else 'jump')); n += 1; cx += dx; cy += dy
            if last: return
    for i, b in enumerate(blocks):
        if i:
            out.extend(encode(0, 0, 'stop')); n += 1
        if b and b[0][2] == 'st':   # go there first: otherwise a long way there ends in a stitch, and thread is dragged across
            move(b[0][0], b[0][1], 'jump')
        for x, y, k in b:
            move(x, y, k)
    out.extend(b'\x00\x00\xf3')
    x0, y0, x1, y1 = box(blocks)
    label = label.encode('ascii', 'ignore').decode()[:16]
    h = ("LA:%-16s\rST:%7d\rCO:%3d\r+X:%5d\r-X:%5d\r+Y:%5d\r-Y:%5d\rAX:+    0\rAY:+    0\rMX:+    0\rMY:+    0\rPD:******\r"
         % (label, n, len(blocks) - 1, max(x1, 0), max(-x0, 0), max(y1, 0), max(-y0, 0))).encode() + b'\x1a'
    with open(path, 'xb') as f:
        f.write(h + b' ' * (512 - len(h)) + bytes(out))

class Glyphs:
    """Letters are read only when a name needs them; `steps` is known up front."""
    def __init__(self, folder, chars):
        self.folder = folder; self.chars = chars; self.cache = {}
    def __contains__(self, c): return c in self.chars
    def __getitem__(self, c):
        if c not in self.cache:
            self.cache[c] = read(os.path.join(self.folder, '%04X.dst' % ord(c)))
        return self.cache[c]

def measure(folder):
    g = {chr(int(f[:-4], 16)): read(os.path.join(folder, f)) for f in os.listdir(folder) if f.endswith('.dst')}
    g = {c: b for c, b in g.items() if b}
    return {'h': {c: box(b)[3] - box(b)[1] for c, b in g.items()}, 'n': {c: len(b) for c, b in g.items()}}

class Font:
    def __init__(self, folder):
        cache = os.path.join(folder, 'metrics.json')   # written when the app is built
        m = json.load(open(cache, encoding='utf-8')) if os.path.exists(cache) else measure(folder)
        h = self.h = m['h']; self.n = m['n']
        self.g = Glyphs(folder, h)
        med = lambda s, d: statistics.median([h[c] for c in s if c in h] or [d])
        self.cap = med('ABCDEFHIKLMNPRSTUVXZ', med(h, 100))
        self.has_lower = any(c.islower() for c in h)
        self.xh = med('acemnorsuvwxz', self.cap) if self.has_lower else self.cap
        self.asc = med('bdhkl', self.cap) if self.has_lower else self.cap
        self.steps = collections.Counter(self.n.values()).most_common(1)[0][0]

    def lift(self, c):
        """Height of the glyph's bottom above the baseline (negative = descends)."""
        h = self.h[c]
        if '\ue000' <= c < '\ue200': c = chr((ord(c) - 0xE000) % 0x100)
        drop = lambda ref, over: -(h - ref) if h > ref * over else 0
        if c in 'gpqy': return drop(self.xh, 1.15)
        if c == 'j': return drop(self.h.get('i', self.asc), 1.12)
        if c == 'f' and self.has_lower: return drop(self.asc, 1.25)
        if c in 'JQ': return drop(self.cap, 1.07)
        if c == '-': return self.xh * 0.45 - h / 2
        if c in '\'"': return self.cap - h
        if c == ',': return -h * 0.5
        return 0

    def find(self, ch):
        for c in (ch, ch.swapcase()):
            if c in self.g: return c
        return None

SWASH = {}   # fonts whose first and last letters have their own forms: name -> 2 or 3
SCRIPT = set()   # joined handwriting (the person ticks it when adding a font): neighbours must touch

def own_settings():
    """Fonts the person added and marked as joined handwriting."""
    try: names = os.listdir(os.path.join(MINE, 'fonts'))
    except OSError: return
    for n in names:
        try:
            if json.load(open(os.path.join(MINE, 'fonts', n, 'font.json'), encoding='utf-8')).get('joined'): SCRIPT.add(n)
        except (OSError, ValueError): pass

def profile(blocks, top):
    """Leftmost and rightmost stitched x in each 5-unit row between the baseline and top."""
    lo, hi = {}, {}
    for b in blocks:
        prev = None
        for x, y, k in b:
            if prev and k == 'st':
                n = max(abs(x - prev[0]), abs(y - prev[1])) // 4 + 1
                for t in range(n + 1):
                    px = prev[0] + (x - prev[0]) * t / n; py = prev[1] + (y - prev[1]) * t / n
                    if 0 <= py <= top:
                        r = int(py // 5); lo[r] = min(lo.get(r, px), px); hi[r] = max(hi.get(r, px), px)
            prev = (x, y)
    return lo, hi

def lay(text, font, script=False, swash=0, spacing=0, lend=None, info=None):
    """One row of letters on a shared baseline: a list of letters, each a list of steps.
    lend(ch), when given, finds a character this font does not have in another font: (family, font) or None.
    info is filled with (character, lending family or None, lending font or None) for each letter drawn."""
    text = text.translate({0x2019: "'", 0x2018: "'", 0x201C: '"', 0x201D: '"', 0x2013: '-', 0x2014: '-'}).strip()
    if not text: raise ValueError('Type a name first.')
    missing = sorted({ch for ch in text if ch != ' ' and not font.find(ch)})
    loans = {ch: got for ch, got in ((ch, lend(ch)) for ch in missing) if got} if lend else {}
    lost = [ch for ch in missing if ch not in loans]
    if lost and (not lend or all(ch in lost for ch in text if ch != ' ')):
        raise ValueError('This font has no letter for:  ' + '  '.join(lost) + '\nPick another font or leave it out.')
    gap = max(15, int(font.cap * 0.07))
    cursor = 0; letters = []; before = None
    ends = {}
    spots = [i for i, ch in enumerate(text) if ch != ' ']
    if swash and (len(spots) == 3 if swash == 3 else len(spots) >= swash):
        ends = {spots[0]: 0xE000, spots[-1]: 0xE100}
    for pos, ch in enumerate(text):
        if ch == ' ':
            cursor += int(font.cap * 0.35); before = None; continue
        if ch in lost:
            continue
        lender, f = loans.get(ch, (None, font))
        c = f.find(ch)
        if pos in ends and not lender and chr(ends[pos] + ord(c)) in f.g: c = chr(ends[pos] + ord(c))
        bl = f.g[c]; x0, y0, x1, y1 = box(bl); up = int(f.lift(c))
        placed = [[(x - x0 + cursor, y - y0 + up, k) for x, y, k in b] for b in bl]
        if info is not None: info.append((ch, lender, f if lender else None))
        if lender:   # a borrowed character stands on its own, it never joins the handwriting
            before = None
        elif script:
            if before:   # slide the letter left until it touches the one before it
                left = profile(placed, font.xh * 1.4)[0]
                near = [before[r] - left[r] for r in left if r in before]
                if near:
                    shift = int(max(near)) - 4   # 0.4 mm of overlap
                    px0, _, px1, _ = box(prior)  # never bury more than 40% of the letter before
                    shift = max(shift, int(px0 + (0.78 if was_cap else 0.6) * (px1 - px0) - box(placed)[0]))
                    placed = [[(x + shift, y, k) for x, y, k in b] for b in placed]
                    cursor += shift
            before = profile(placed, font.xh * 1.4)[1]; prior = placed; was_cap = ch.isupper()
        # always jump to the start of a letter so no stitch is dragged from the previous one
        placed = [[(b[0][0], b[0][1], 'jump')] + b for b in placed]
        n = f.steps
        if len(placed) > n and len(placed) % n == 0:   # dotted letters: stem 1,2,3 then dot 1,2,3
            placed = [sum(placed[i::n], []) for i in range(n)]
        letters.append(placed); cursor += x1 - x0 + gap + spacing
    return letters

def merge(letters):
    """All letters' step 1, then all step 2, ... so the machine stops as few times as possible."""
    if len({len(l) for l in letters}) == 1:
        blocks = [sum((l[i] for l in letters), []) for i in range(len(letters[0]))]
        grouped = True
    else:
        blocks = [b for l in letters for b in l]; grouped = False
    return blocks, grouped

def centre(blocks):
    x0, y0, x1, y1 = box(blocks); mx = (x0 + x1) // 2; my = (y0 + y1) // 2
    return [[(x - mx, y - my, k) for x, y, k in b] for b in blocks]

def compose(text, font, script=False, swash=0):
    blocks, grouped = merge(lay(text, font, script, swash))
    return centre(blocks), grouped

def touch(a, b, height):
    """Where two neighbouring letters meet (or come closest): the point they are pinned at when a cursive word curves."""
    pa = [(x, y) for bl in a for x, y, k in bl if k == 'st']; pb = [(x, y) for bl in b for x, y, k in bl if k == 'st']
    lo = min(x for x, _ in pb) - 30; hi = max(x for x, _ in pa) + 30
    pa = [p for p in pa if p[0] >= min(lo, hi - 60)]; pb = [p for p in pb if p[0] <= max(hi, lo + 60)]
    reach = 8
    while True:
        grid = {}
        for x, y in pb: grid.setdefault((x // reach, y // reach), []).append((x, y))
        near = []
        for x, y in pa:
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for u, v in grid.get((x // reach + i, y // reach + j), ()):
                        d = math.hypot(x - u, y - v)
                        if d <= reach: near.append((d, (x + u) / 2, (y + v) / 2))
        if near or reach > 4000: break
        reach *= 3
    if not near: return (hi + lo) / 2, 0
    closest = min(near)[0]
    near = [(x, y) for d, x, y in near if d <= closest + 5]
    _, at = min((abs(y - height), y) for _, y in near)   # a joining stroke sits low, not up among the loops
    mine = [(x, y) for x, y in near if abs(y - at) <= 25]
    return sum(x for x, _ in mine) / len(mine), sum(y for _, y in mine) / len(mine)

def chain(letters, mid, r, height):
    """Curve joined handwriting without stretching a stitch: each letter turns whole, pinned where it meets the one before."""
    out = []; last = None; before = None
    for l in letters:
        lx0, _, lx1, _ = box(l); cx = (lx0 + lx1) / 2
        t = (cx - mid) / r; c = math.cos(t); s = math.sin(t)
        turn = lambda dx, dy, c=c, s=s: (dx * c + dy * s, dy * c - dx * s)
        if before is None:
            px, py = cx, 0; qx, qy = mid + r * s, r * c - r
        else:
            px, py = touch(before, l, height); qx, qy = last(px, py)
        def move(x, y, turn=turn, px=px, py=py, qx=qx, qy=qy):
            dx, dy = turn(x - px, y - py)
            return qx + dx, qy + dy
        out.append([[tuple(round(v) for v in move(x, y)) + (k,) for x, y, k in b] for b in l])
        last = move; before = l
    return out

def arch(letters, curve, script):
    """Bend a row. curve: -100 (deep smile) .. 0 (straight) .. 100 (half circle arch)."""
    a = max(-100, min(100, curve)) / 100 * math.pi
    if abs(a) < 0.02: return letters
    x0, y0, x1, y1 = box([b for l in letters for b in l])
    mid = (x0 + x1) / 2; r = (x1 - x0) / a
    if script: return chain(letters, mid, r, (y1 - y0) * 0.15)
    out = []
    for l in letters:
        lx0, _, lx1, _ = box(l); cx = (lx0 + lx1) / 2
        def move(x, y):
            t = (cx - mid) / r; dx = x - cx   # every letter stays true to shape and only turns
            return (round(mid + r * math.sin(t) + dx * math.cos(t) + y * math.sin(t)),
                    round(r * math.cos(t) - r - dx * math.sin(t) + y * math.cos(t)))
        out.append([[move(x, y) + (k,) for x, y, k in b] for b in l])
    return out

QUOTES = {0x2019: "'", 0x2018: "'", 0x201C: '"', 0x201D: '"', 0x2013: '-', 0x2014: '-'}

def nudge(letter, dx=0.0, dy=0.0, tilt=0.0):
    """Move one letter (inches) and turn it about its own middle (degrees, anticlockwise). Never resized: resizing spoils stitches."""
    if not (dx or dy or tilt):
        return letter
    x0, y0, x1, y1 = box(letter); cx = (x0 + x1) / 2; cy = (y0 + y1) / 2
    c = math.cos(math.radians(tilt)); s = math.sin(math.radians(tilt))
    mx = dx * 254; my = dy * 254
    return [[(round(cx + (x - cx) * c - (y - cy) * s + mx), round(cy + (x - cx) * s + (y - cy) * c + my), k) for x, y, k in b] for b in letter]

def turn(blocks, degrees, cx, cy):
    """Turn stitches about a point, anticlockwise. Turning moves no stitch closer to another, so density stays as digitized."""
    if not degrees:
        return blocks
    c = math.cos(math.radians(degrees)); s = math.sin(math.radians(degrees))
    return [[(round(cx + (x - cx) * c - (y - cy) * s), round(cy + (x - cx) * s + (y - cy) * c), k) for x, y, k in b] for b in blocks]

def families():
    """Every font there is to use: family -> folder. A font the person added wins over one of the same name."""
    out = {}
    for root in (FONTS, os.path.join(MINE, 'fonts')):
        if not os.path.isdir(root): continue
        for f in os.listdir(root):
            if os.path.isdir(os.path.join(root, f)): out[f] = os.path.join(root, f)
    return out

_chars = {}
def chars_of(family):
    """The characters a font has. Its sizes are cut alike, so any one of them having it counts."""
    d = family_dir(family)
    if d not in _chars:
        have = set()
        for s in os.listdir(d):
            if os.path.isdir(os.path.join(d, s)):
                have |= {chr(int(f[:-4], 16)) for f in os.listdir(os.path.join(d, s)) if f.endswith('.dst')}
        _chars[d] = ''.join(sorted(c for c in have if not '\ue000' <= c < '\uf000'))
    return _chars[d]

_kinds = {}
def kinds():
    """family -> (which list it sits in, whether it is raised puff lettering)."""
    if not _kinds:
        try:
            t = open(os.path.join(HERE, 'cards.js'), encoding='utf-8').read()
            for g in json.loads(t[t.index('['):t.rindex(']') + 1]):
                for c in g['cards']: _kinds[c['family']] = (g['title'], bool(c.get('puff')))
        except (OSError, ValueError): pass
        for f, d in families().items():
            try: _kinds.setdefault(f, ('', bool(json.load(open(os.path.join(d, 'card.json'), encoding='utf-8')).get('puff'))))
            except (OSError, ValueError): pass
    return _kinds

PLAIN = ('Starter Block',)   # the calmest lettering to borrow from

def lender(ch, family, font, size, font_for):
    """A font to borrow one missing character from: a one-step font for a one-step font, of the same kind, plain before
    fancy, at the size whose capitals are closest in height. Raised puff lettering is only lent to puff."""
    group, puff = kinds().get(family, ('', False))
    best = None
    for other, folder in sorted(families().items()):
        theirs, raised = kinds().get(other, ('', False))
        have = chars_of(other)
        if other == family or raised != puff or not (ch in have or ch.swapcase() in have): continue
        sizes = sorted((s for s in os.listdir(folder) if os.path.isdir(os.path.join(folder, s))), key=size_key)
        first = font_for(other, min(sizes, key=lambda s: abs(size_key(s) - size_key(size))))
        plain = PLAIN.index(other) if other in PLAIN else len(PLAIN)
        if font.steps > 1:   # it sews on its own stops whatever it is, so the plainest letter is the one to take
            rank = (other != PLAIN[0], first.steps != 1, plain, theirs != group, False)
        else:
            rank = (first.steps != 1, theirs != group, plain, (other in SCRIPT) != (family in SCRIPT), abs(first.cap - font.cap) / font.cap > 0.25)
        if best is None or rank < best[0]:
            best = (rank, other, sizes)
    if not best: return None
    _, other, sizes = best
    fonts = [font_for(other, s) for s in sizes]
    f = min(fonts, key=lambda f: abs(f.cap - font.cap))
    return (other, f) if f.find(ch) else None

def touching(a, b):
    """True when any letter box in one list overlaps any in the other."""
    return any(p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3] for p in a for q in b)

def design(rows, align='center', gap=0.25, font_for=None, marks=None, ref=None, borrowed=None, over=None, tops=None, cloth=None, parts=None):
    """Several pieces of words, each with its own font, size, letter spacing and curve.
    rows: [{text, family, size, spacing (inches), curve, beside, turn (degrees), tweaks {letter number: {dx, dy, tilt}}, shift {dx, dy}}];
    gap: inches between lines. A piece with beside set sits on the same line as the one before it, on the same baseline;
    one with over set is written across the middle of the one before it, and moves with it.
    Where pieces overlap, the one on top is sewn after the one under it: a word set on top, or lettering over applique.
    over, when given, is filled with (top row, row under it) for each such pair.
    marks, when given, is filled with each letter's place: {r: row, i: letter number, c: the letter, box, moved}.
    ref, when given, is filled with the box the words take before any letter or row was moved: the design is centred on it, so
    dragging one letter never moves the rest.
    tops, when given, takes the words set on top instead of the returned blocks, so the caller can sew them after anything else.
    borrowed, when given, is filled with each character a font does not have: {r, c, family, lender (None: no font has it)}."""
    font_for = font_for or (lambda f, s: Font(os.path.join(family_dir(f), s)))
    lines = []; short = []
    for i, row in enumerate(rows):
        text = row.get('text', '').strip(); family = row['family']
        font = font_for(family, row['size'])
        if not text:   # an empty line is breathing room; a box nobody has typed in yet takes none
            if not row.get('skip'): lines.append(int(font.cap * 0.5))
            continue
        info = []
        try:
            letters = lay(text, font, family in SCRIPT, SWASH.get(family, 0), int(float(row.get('spacing', 0)) * 254),
                          lambda ch, a=(family, font, row['size']): lender(ch, a[0], a[1], a[2], font_for), info)
        except ValueError as e:
            raise ValueError('Row %d: %s' % (i + 1, e) if len(rows) > 1 else str(e))
        letters = arch(letters, float(row.get('curve', 0)), family in SCRIPT)
        if borrowed is not None:
            drawn = {ch for ch, *_ in info}
            borrowed += [{'r': i, 'c': ch, 'family': family, 'lender': other} for ch, other in dict.fromkeys((c, o) for c, o, _ in info if o)]
            borrowed += [{'r': i, 'c': ch, 'family': family, 'lender': None} for ch in dict.fromkeys(text.translate(QUOTES)) if ch != ' ' and ch not in drawn]
        short += sorted({c for c in (font.find(ch) for ch in text if ch != ' ') if c and font.n[c] < font.steps})
        piece = {'r': i, 'row': row, 'family': family, 'font': font, 'letters': letters, 'info': info, 'box': box([b for l in letters for b in l])}
        if (row.get('beside') or row.get('over')) and lines and isinstance(lines[-1], list): lines[-1].append(piece)
        else: lines.append([piece])

    placed = []; top = 0; found = []; held = []
    for line in lines:
        if not isinstance(line, list):
            top -= line; continue
        right = None; under = None
        for p in line:   # left to right, a word space apart; a word set on top sits over the middle of the one before it
            x0, y0, x1, y1 = p['box']; s = p['row'].get('shift') or {}
            p['shift'] = (int(float(s.get('dx', 0)) * 254), int(float(s.get('dy', 0)) * 254))
            if p['row'].get('over') and under:
                bx0, by0, bx1, by1 = under['box']
                p['ox'] = under['ox'] + (bx0 + bx1 - x0 - x1) // 2
                p['oy'] = under['oy'] + by0 + int((by1 - by0) * ACROSS.get(p['row'].get('at'), 0.5)) - (y0 + y1) // 2
                p['follow'] = under['shift']
            else:
                p['ox'] = 0 if right is None else right + int(max(p['font'].cap, under['font'].cap) * 0.35) - x0
                p['oy'] = 0; p['follow'] = (0, 0); right = p['ox'] + x1; under = p
        lx0 = min(p['box'][0] + p['ox'] for p in line); lx1 = max(p['box'][2] + p['ox'] for p in line)
        ly0 = min(p['box'][1] + p['oy'] for p in line); ly1 = max(p['box'][3] + p['oy'] for p in line)
        across = {'left': -lx0, 'center': -(lx0 + lx1) // 2, 'right': -lx1}[align]
        down = top - ly1
        for p in line:
            row = p['row']; i = p['r']; family = p['family']; letters = p['letters']
            sdx, sdy = p['shift']; fx, fy = p['follow']; oy = p['oy']
            dx = across + p['ox'] + sdx + fx; dy = down + oy + sdy + fy
            # the line is laid out and lined up first; a moved letter then goes where it was told, so moving one never moves the rest
            x0, y0, x1, y1 = p['box']
            home = (x0 + across + p['ox'], y0 + down + oy, x1 + across + p['ox'], y1 + down + oy)
            held.append(home)
            sdx += fx; sdy += fy
            here = {'r': i, 'steps': p['font'].steps, 'family': family, 'over': bool(row.get('over') or row.get('onto')), 'cut': row.get('cut', True) is not False, 'gap': space(row), 'letters': [], 'boxes': []}
            placed.append(here)
            tweaks = row.get('tweaks') or {}
            spun = float(row.get('turn') or 0)   # the whole word turns about its own middle, where it now sits
            mid = ((home[0] + home[2]) / 2 + sdx, (home[1] + home[3]) / 2 + sdy)
            for j, l in enumerate(letters):
                ch, other, lent = p['info'][j]
                l = turn([[(x + dx, y + dy, k) for x, y, k in b] for b in l], spun, *mid)
                t = tweaks.get(str(j)) or {}
                moved = bool(spun or float(t.get('dx', 0)) or float(t.get('dy', 0)) or float(t.get('tilt', 0)))
                l = nudge(l, float(t.get('dx', 0)), float(t.get('dy', 0)), float(t.get('tilt', 0)))
                # a borrowed character sews with the rest when both are one-step; otherwise on its own stops, so steps never mix
                key = other if other and not (lent.steps == 1 and p['font'].steps == 1) else family
                here['letters'].append((key, l)); here['boxes'].append(box(l))
                found.append({'r': i, 'i': j, 'c': ch, 'box': box(l), 'moved': moved, 'script': family in SCRIPT})
        top -= (ly1 - ly0) + int(float(gap) * 254)
    if not placed: raise ValueError('Type a name first.')
    whole = [(p, list(p['letters']), []) for p in placed]   # each letter as the font drew it, and the words it is cut round
    for top in placed:   # letters under a word written across them are cut away round it
        if not (top['over'] and top['cut'] and any(k == 'st' for _, l in top['letters'] for b in l for _, _, k in b)): continue
        channel = None
        for p in placed:
            if p['over'] or not touching(top['boxes'], p['boxes']): continue
            channel = channel or cutout.channel([l for _, l in top['letters']], top['gap'])
            p['letters'] = [(key, channel.cut(l, p['steps'])) for key, l in p['letters']]
            next(w for q, _, w in whole if q is p).append(channel)
    # who is on top: words set on top, then lettering over applique (fewer steps over more), then the later box
    order = sorted(range(len(placed)), key=lambda k: (placed[k]['over'], -placed[k]['steps'], placed[k]['r']))
    level = [0] * len(placed)
    for n, k in enumerate(order):
        a = placed[k]
        for j in order[:n]:
            b = placed[j]; meant = a['over'] or a['steps'] < b['steps']
            if (meant or a['family'] != b['family']) and touching(a['boxes'], b['boxes']):
                level[k] = max(level[k], level[j] + 1)
                if meant and over is not None: over.append((a['r'], b['r']))
    blocks = []; counts = []
    for high in sorted(set(level)):   # what is underneath is finished first; letters of the same font sew together
        here = [(f, l, (p['r'], j)) for k, p in enumerate(placed) if level[k] == high and not (p['over'] and tops is not None) for j, (f, l) in enumerate(p['letters'])]
        for f in dict.fromkeys(f for f, _, _ in here):
            some = [(l, who) for fam, l, who in here if fam == f]
            b, grouped = merge([l for l, _ in some])
            if parts is not None:
                parts += layered(some, grouped, len(blocks))
            blocks += b; counts.append((f, len(b), grouped))
    x0 = min(h[0] for h in held); y0 = min(h[1] for h in held); x1 = max(h[2] for h in held); y1 = max(h[3] for h in held)
    mx = (x0 + x1) // 2; my = (y0 + y1) // 2
    if marks is not None:
        for f in found:
            a, b, c, d = f['box']; f['box'] = (a - mx, b - my, c - mx, d - my); marks.append(f)
    if ref is not None:
        ref[:] = [x0 - mx, y0 - my, x1 - mx, y1 - my]
    if cloth is not None:
        cloth += [{'group': f, 'who': (p['r'], j), 'letter': l, 'steps': p['steps'], 'channels': c, 'shift': (-mx, -my)} for p, ls, c in whole for j, (f, l) in enumerate(ls)]
    if tops is not None:
        tops += [{'r': p['r'], 'cut': p['cut'], 'gap': p['gap'],
                  'letters': [(f, [[(x - mx, y - my, k) for x, y, k in b] for b in l]) for f, l in p['letters']]} for p in placed if p['over']]
    if parts is not None:
        parts[:] = [(who, [(n, [(x - mx, y - my, k) for x, y, k in b]) for n, b in steps]) for who, steps in parts]
    return [[(x - mx, y - my, k) for x, y, k in b] for b in blocks], counts, short

def layered(some, grouped, start):
    """Who each stitch belongs to: [(owner, [(colour step, stitches)])] for letters merged from this colour step on."""
    out = []
    for l, who in some:
        out.append((who, [(start + i, b) for i, b in enumerate(l)]))
        if not grouped: start += len(l)
    return out

ACROSS = {'top': 0.7, 'middle': 0.5, 'bottom': 0.3}   # how far up the letters underneath a word on top sits

def space(row):
    """The clear fabric round a word on top, in tenths of a millimetre."""
    try: mm = float(row.get('space') or 2)
    except ValueError: mm = 2.0
    return int(round(min(5.0, max(1.0, mm)) * 10))

def size_key(s):
    try: return float(s.split()[0])
    except ValueError: return 0

def build(text, font, script, swash=0):
    """The stitched design for a name, plus the plain-words note about it."""
    blocks, grouped = compose(text, font, script, swash)
    short = sorted({c for c in (font.find(ch) for ch in text if ch != ' ') if c and font.n[c] < font.steps})
    x0, y0, x1, y1 = box(blocks)
    note = '%d step%s%s, %.1f x %.1f inches' % (len(blocks), '' if len(blocks) == 1 else 's',
                                               '' if grouped else ' (letter by letter)', (x1-x0)/254, (y1-y0)/254)
    if short:
        note += '. CHECK: %s ha%s fewer than the usual %d steps in this font' % (', '.join(short), 's' if len(short) == 1 else 've', font.steps)
    return blocks, note

def save(blocks, text, tail, outdir=OUT):
    os.makedirs(outdir, exist_ok=True)
    safe = ''.join(c for c in text.strip() if c not in '/\\:*?"<>|' and ord(c) >= 32).strip('. ') or 'Name'
    base = '%s - %s' % (safe[:60], tail); path = os.path.join(outdir, base + '.dst'); i = 2
    while os.path.exists(path):   # never write over an earlier file
        path = os.path.join(outdir, '%s (%d).dst' % (base, i)); i += 1
    write(path, blocks, safe)
    return path

def make(text, family, size, outdir=OUT):
    blocks, note = build(text, Font(os.path.join(family_dir(family), size)), family in SCRIPT, SWASH.get(family, 0))
    return save(blocks, text, '%s - %s' % (family, size), outdir), note

own_settings()

if __name__ == '__main__':
    a = sys.argv[1:]
    try:
        if a[0] == '--families': print('\n'.join(sorted(os.listdir(FONTS))))
        elif a[0] == '--sizes': print('\n'.join(sorted(os.listdir(os.path.join(FONTS, a[1])), key=size_key)))
        else: print('\n'.join(make(*a[:3])))
    except ValueError as e:
        sys.exit(str(e))
