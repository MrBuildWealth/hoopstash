"""Cut letters away around a word written across them: a clear channel round the word, and along the new edge of each
applique letter its own placement line, tack down and satin border, the way the professionals do it.

Stitches are in tenths of a millimetre. The sums are done on a picture 0.2 mm a dot, each row of dots kept as one whole
number, which is quick without any extra software."""
import math, statistics, marshal, hashlib
from operator import or_

DOT = 2          # units (0.1 mm) in one dot
GAP = 20         # clear fabric left round the word: 2 mm
BRIDGE = 45      # a sliver of fabric narrower than twice this, between two strokes of the word, goes too
SPACING = 3.8    # satin, along the edge

def _span(a, b):
    return ((1 << (b - a + 1)) - 1) << a if b >= a else 0

def mark(data):
    """A short fingerprint of stitches (lists and tuples of numbers), the same for the same stitches."""
    return hashlib.sha1(marshal.dumps(data, 2)).digest()

class Grid:
    def __init__(self, x0, y0, x1, y1, pad):
        self.x0 = x0 - pad; self.y0 = y0 - pad
        self.w = int((x1 - x0 + 2 * pad) // DOT) + 1; self.h = int((y1 - y0 + 2 * pad) // DOT) + 1
        self.all = _span(0, self.w - 1)

    def empty(self):
        return [0] * self.h

    def has(self, m, x, y):
        j = int((y - self.y0) / DOT + 0.5)
        if not 0 <= j < self.h: return False
        i = int((x - self.x0) / DOT + 0.5)
        return 0 <= i < self.w and m[j] >> i & 1 == 1

    def line(self, m, a, b):
        ax, ay = a[0], a[1]; bx, by = b[0], b[1]; dx = bx - ax; dy = by - ay
        x0 = self.x0; y0 = self.y0; w = self.w; h = self.h
        n = int(max(abs(dx), abs(dy)) / DOT) + 1
        i = int((ax - x0) / DOT + 0.5); j = int((ay - y0) / DOT + 0.5); e = int((bx - x0) / DOT + 0.5); f = int((by - y0) / DOT + 0.5)
        if 0 <= i < w and 0 <= e < w and 0 <= j < h and 0 <= f < h:   # both ends on the picture, so every dot between them is
            if not dy:   # straight across: the dots are one unbroken run
                m[j] |= ((2 << abs(e - i)) - 1) << min(i, e)
                return
            for t in range(n + 1):
                m[int((ay + dy * t / n - y0) / DOT + 0.5)] |= 1 << int((ax + dx * t / n - x0) / DOT + 0.5)
            return
        for t in range(n + 1):
            i = int((ax + dx * t / n - x0) / DOT + 0.5); j = int((ay + dy * t / n - y0) / DOT + 0.5)
            if 0 <= j < h and 0 <= i < w: m[j] |= 1 << i

    def draw(self, blocks):
        m = self.empty()
        for b in blocks:
            last = None
            for x, y, k in b:
                if last and k == 'st': self.line(m, last, (x, y))
                last = (x, y)
        return m

    def grow(self, m, units):
        """Every dot within this distance of a set dot."""
        r = units / DOT; h = self.h; full = self.all
        reach = [int(math.sqrt(r * r - dy * dy)) for dy in range(int(r) + 1)]   # how far sideways, this many rows away
        wide = {}; rows = [v & full for v in m]; have = 0
        for k in sorted(set(reach)):   # each width is made from the one before it
            more = k - have
            if more:
                done = 0
                while done < more:
                    s = min(done + 1, more - done); rows = [v | (v << s) | (v >> s) if v else 0 for v in rows]; done += s
                rows = [v & full for v in rows]; have = k
            wide[k] = rows
        out = list(wide[reach[0]])
        for dy in range(1, min(len(reach), h)):
            src = wide[reach[dy]]
            out[:h - dy] = map(or_, out[:h - dy], src[dy:])
            out[dy:] = map(or_, out[dy:], src[:h - dy])
        return out

    def _run(self, seed, free):
        """Spread along one row: every free dot joined to a seed dot."""
        r = seed & free
        if not r: return 0
        r |= (((free + r) ^ free ^ r) & free)          # to the right: the carry runs along the free dots
        f = free; s = 1
        while s < self.w:                               # to the left, doubling the stride
            r |= f & (r >> s); f &= f >> s; s *= 2
        return r & free

    def flood(self, seed, free):
        got = [self._run(seed[j], free[j]) for j in range(self.h)]
        while True:
            moved = False
            for order in (range(1, self.h), range(self.h - 2, -1, -1)):
                for j in order:
                    near = got[j - 1] if order.step == 1 else got[j + 1]
                    more = near & free[j] & ~got[j]
                    if more:
                        got[j] = self._run(got[j] | more, free[j]); moved = True
            if not moved: return got

    def edge(self):
        m = self.empty()
        m[0] = m[-1] = self.all
        side = 1 | (1 << (self.w - 1))
        return [v | side for v in m]

    def closed(self, m, units):
        """The shape with its narrow nooks filled in: grown, then taken back by the same amount."""
        out = self.grow(m, units)
        back = self.grow([~v & self.all for v in out], units)
        return [(~b & self.all) | a for a, b in zip(m, back)]

    def filled(self, m):
        """The shape with its holes filled."""
        outside = self.flood(self.edge(), [~v & self.all for v in m])
        return [~v & self.all for v in outside]

    def inside(self, outline, reach=3 * DOT):
        """What a letter's placement line encloses, counters left open: 1st, 3rd, ... region in from outside."""
        free = [~v & self.all for v in outline]
        seen = self.flood(self.edge(), free); front = seen; fabric = self.empty(); depth = 1
        while depth < 8:
            step = self.grow(front, reach)
            front = self.flood([step[j] & ~seen[j] for j in range(self.h)], [free[j] & ~seen[j] for j in range(self.h)])
            if not any(front): break
            seen = [seen[j] | front[j] for j in range(self.h)]
            if depth % 2: fabric = [fabric[j] | front[j] for j in range(self.h)]
            depth += 1
        return fabric

    def contours(self, m):
        """The edge of a shape as lines of points."""
        joins = {}
        def join(a, b):
            joins.setdefault(a, []).append(b); joins.setdefault(b, []).append(a)
        for j in range(self.h - 1):
            a = m[j]; b = m[j + 1]
            mixed = (a | a >> 1 | b | b >> 1) & ~(a & a >> 1 & b & b >> 1) & (self.all >> 1)
            while mixed:
                low = mixed & -mixed; i = low.bit_length() - 1; mixed ^= low
                c = (a >> i & 1) | (a >> (i + 1) & 1) << 1 | (b >> (i + 1) & 1) << 2 | (b >> i & 1) << 3
                below, right, above, left = (2 * i + 1, 2 * j), (2 * i + 2, 2 * j + 1), (2 * i + 1, 2 * j + 2), (2 * i, 2 * j + 1)
                for p, q in {1: [(left, below)], 2: [(below, right)], 3: [(left, right)], 4: [(right, above)], 5: [(left, above), (below, right)],
                             6: [(below, above)], 7: [(left, above)], 8: [(above, left)], 9: [(above, below)], 10: [(below, left), (right, above)],
                             11: [(above, right)], 12: [(right, left)], 13: [(right, below)], 14: [(below, left)]}.get(c, []):
                    join(p, q)
        out = []; used = set()
        for start in joins:
            if start in used: continue
            path = [start]; used.add(start)
            for end in (0, 1):
                while True:
                    at = path[-1]
                    nxt = next((p for p in joins[at] if p not in used), None)
                    if nxt is None: break
                    path.append(nxt); used.add(nxt)
                path.reverse()
            if len(path) > 2 and path[0] in joins[path[-1]]: path.append(path[0])
            out.append([(self.x0 + x * DOT / 2.0, self.y0 + y * DOT / 2.0) for x, y in path])
        return out

def _length(p):
    return sum(math.dist(a, b) for a, b in zip(p, p[1:]))

def _walk(p, step):
    """Points this far apart along a line, with its two ends."""
    out = [p[0]]; need = step
    for a, b in zip(p, p[1:]):
        d = math.dist(a, b); at = 0.0
        while d - at >= need:
            at += need; need = step
            out.append((a[0] + (b[0] - a[0]) * at / d, a[1] + (b[1] - a[1]) * at / d))
        need -= d - at
    if math.dist(out[-1], p[-1]) > step * 0.3: out.append(p[-1])
    else: out[-1] = p[-1]
    return out

def _smooth(p, reach=4):
    n = len(p); closed = n > 4 and p[0] == p[-1]
    q = p[:-1] if closed else p; m = len(q); out = []
    for i in range(m):
        take = [q[(i + d) % m] for d in range(-reach, reach + 1)] if closed else q[max(0, i - reach):i + reach + 1]
        out.append((sum(x for x, _ in take) / len(take), sum(y for _, y in take) / len(take)))
    if closed: out.append(out[0])
    else: out[0] = p[0]; out[-1] = p[-1]
    return out

def _run(path, step):
    pts = _walk(path, step)
    return [(round(pts[0][0]), round(pts[0][1]), 'jump')] + [(round(x), round(y), 'st') for x, y in pts]

def _satin(path, width):
    """A centre run to hold it, then the zigzag across the edge."""
    out = _run(path, 25)
    pts = _walk(path, SPACING / 2)
    out.append((round(pts[0][0]), round(pts[0][1]), 'jump'))
    for i, (x, y) in enumerate(pts):
        a = pts[max(0, i - 5)]; b = pts[min(len(pts) - 1, i + 5)]
        dx, dy = b[0] - a[0], b[1] - a[1]; d = math.hypot(dx, dy) or 1.0
        side = width / 2.0 if i % 2 else -width / 2.0
        out.append((round(x - dy / d * side), round(y + dx / d * side), 'st'))
    return out

def _clip(block, gone):
    """The block without the parts of its stitches that fall where gone(x, y) is true."""
    out = []; last = None; broken = False
    for x, y, k in block:
        if k == 'jump' or last is None:
            out.append((x, y, k)); last = (x, y); broken = False
            continue
        ax, ay = last; n = max(1, int(max(abs(x - ax), abs(y - ay)) / DOT) + 1)
        pts = [(ax + (x - ax) * t / n, ay + (y - ay) * t / n) for t in range(n + 1)]
        flags = [gone(px, py) for px, py in pts]
        if not any(flags):
            if broken: out.append((ax, ay, 'jump')); broken = False
            out.append((x, y, k))
        else:
            for t in range(1, n + 1):
                px, py = round(pts[t][0]), round(pts[t][1])
                if not flags[t] and flags[t - 1]:
                    out.append((px, py, 'jump')); broken = False
                elif flags[t] and not flags[t - 1]:
                    q = (round(pts[t - 1][0]), round(pts[t - 1][1]))
                    if not broken and q != (ax, ay): out.append(q + (k,))
                    broken = True
            if not flags[n]:
                if broken: out.append((x, y, 'jump')); broken = False
                else: out.append((x, y, k))
            else:
                broken = True
        last = (x, y)
    while out and out[-1][2] == 'jump': out.pop()
    return out

def _median_stitch(block):
    d = [math.dist((ax, ay), (bx, by)) for (ax, ay, _), (bx, by, k) in zip(block, block[1:]) if k == 'st']
    return statistics.median(d) if d else 0

class Channel:
    """The clear way round one word."""
    def __init__(self, word, gap=GAP):
        blocks = [b for letter in word for b in letter]
        pts = [(x, y) for b in blocks for x, y, k in b if k == 'st']
        xs, ys = zip(*pts); self.box = (min(xs), min(ys), max(xs), max(ys))
        self.gap = gap
        self.grid = Grid(*self.box, pad=gap + BRIDGE + 140)
        self.clear = self.grid.filled(self.grid.closed(self.grid.grow(self.grid.draw(blocks), gap), BRIDGE))
        self.edges = {}; self.grown = {}; self.done = {}; self.fabrics = {}
        self.key = mark((gap, blocks))

    def away(self, off):
        """The channel, pushed out by this much (the inner layer of a double applique sits back behind the outer one)."""
        if off not in self.grown:
            self.grown[off] = self.clear if not off else self.grid.filled(self.grid.grow(self.clear, off))
        return self.grown[off]

    def edge(self, width, off=0):
        """Where the middle of the new border runs for a border this wide: its inner side meets the clear channel."""
        if (width, off) not in self.edges:
            self.edges[width, off] = [_smooth(p) for p in self.grid.contours(self.grid.filled(self.grid.grow(self.away(off), width / 2.0)))]
        return self.edges[width, off]

    def gone(self, x, y, off=0):
        return self.grid.has(self.away(off), x, y)

    def crumbs(self, block, gone):
        """Drop the tiny left-over bits beside the channel: a few millimetres of thread on a sliver of fabric."""
        runs = [[]]
        for p in block:
            if p[2] == 'jump' and any(q[2] == 'st' for q in runs[-1]): runs.append([])
            runs[-1].append(p)
        def crumb(run):
            xs = [p[0] for p in run]; ys = [p[1] for p in run]
            return (max(xs) - min(xs) < 45 and max(ys) - min(ys) < 45
                    and any(gone(x + dx, y + dy) for x, y in zip(xs, ys) for dx, dy in ((30, 0), (-30, 0), (0, 30), (0, -30))))
        out = [p for r in runs if r and not crumb(r) for p in r]
        while out and out[-1][2] == 'jump': out.pop()
        return out

    def fabric(self, placement, off):
        """What one placement line encloses, and the slivers of it the channel would leave behind. Asked for again and
        again (the cut, the picture, the cut file), so worked out once; nobody changes what comes back."""
        key = (off, mark(placement))
        if key not in self.fabrics:
            if len(self.fabrics) > 200: self.fabrics.clear()
            self.fabrics[key] = self._fabric(placement, off)
        return self.fabrics[key]

    def under(self, shape, off):
        """The channel as it lies on another picture: gone() for every dot of it, a whole row at a time."""
        g = self.grid; clear = self.away(off)
        cols = [int((shape.x0 + i * DOT - g.x0) / DOT + 0.5) for i in (0, shape.w - 1)]
        rows = [int((shape.y0 + j * DOT - g.y0) / DOT + 0.5) for j in range(shape.h)]
        if cols[1] - cols[0] != shape.w - 1:   # half off the edge of the channel's picture: ask dot by dot
            return [sum(1 << i for i in range(shape.w) if self.gone(shape.x0 + i * DOT, shape.y0 + j * DOT, off)) for j in range(shape.h)]
        at = cols[0]
        return [((clear[j] >> at if at >= 0 else clear[j] << -at) & shape.all) if 0 <= j < g.h else 0 for j in rows]

    def _fabric(self, placement, off):
        xs, ys = zip(*[(x, y) for x, y, k in placement])
        shape = Grid(min(xs), min(ys), max(xs), max(ys), pad=40)
        fab = shape.inside(shape.draw([placement]))
        def erode(m, u):
            return [~v & shape.all for v in shape.grow([~v & shape.all for v in m], u)]
        cut = self.under(shape, off)
        rest = [f & ~c for f, c in zip(fab, cut)]
        r = next((k for k in (25, 20, 15, 10) if any(erode(fab, k / 0.6))), 6)
        sound = shape.flood(erode(rest, r), rest)
        near = shape.flood([a & b for a, b in zip(shape.grow(cut, 6), rest)], rest)
        sliver = [a & ~b for a, b in zip(near, sound)]
        left = [a & ~b for a, b in zip(near, sliver)]   # small islands go too: under 1.5 square centimetres they read as a blot
        while any(left):
            j = next(j for j in range(shape.h) if left[j]); seed = shape.empty(); seed[j] = left[j] & -left[j]
            part = shape.flood(seed, rest)
            if sum(bin(v).count('1') for v in part) * DOT * DOT < 15000: sliver = [a | b for a, b in zip(sliver, part)]
            left = [a & ~b for a, b in zip(left, part)]
        return shape, shape.grow(fab, 6), shape.grow(sliver, 20) if any(sliver) else sliver   # a little over the old line, so the new border joins it

    def covered(self, block, satin, shape, off):
        """A placement or tack down line beside the cut with no border left over it would show as a loose thread: drop it."""
        under = shape.grow(shape.draw([satin]), 40)
        runs = [[]]
        for p in block:
            if p[2] == 'jump' and any(q[2] == 'st' for q in runs[-1]): runs.append([])
            runs[-1].append(p)
        def loose(run):
            pts = [(ax + (bx - ax) * t / 6, ay + (by - ay) * t / 6) for (ax, ay, _), (bx, by, k) in zip(run, run[1:]) if k == 'st' for t in range(7)]
            if not pts or sum(shape.has(under, *p) for p in pts) >= 0.5 * len(pts): return False
            x0, y0, x1, y1 = self.box; m = off + 80   # only beside the word: the rest of the letter is left as the font drew it
            return any(x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m for x, y in pts)
        out = [p for r in runs if r and not loose(r) for p in r]
        while out and out[-1][2] == 'jump': out.pop()
        return out

    def borders(self, letter):
        """Each applique layer as (placement step, border step, is it a bean stitch). The placement is the run round the
        shape; a satin border has many times its stitches and follows the same line; a bean border is about as long."""
        first = next((p for b in letter for p in b), (0, 0)); ox, oy = first[0], first[1]
        key = mark([[(x - ox, y - oy, k) for x, y, k in b] for b in letter])   # moving a letter changes none of this
        if key not in _borders:
            if len(_borders) > 600: _borders.clear()
            _borders[key] = _find_borders(letter)
        return list(_borders[key])

    def cut(self, letter, steps):
        """One letter (a list of its sewing steps) with the channel taken out of it. A cut already made is not made again."""
        key = (steps, tuple(tuple(b) for b in letter))
        if key not in self.done:
            if len(self.done) > 300: self.done.clear()
            self.done[key] = self._cut(letter, steps)
        return [list(b) for b in self.done[key]]

    def _cut(self, letter, steps):
        x0, y0, x1, y1 = self.box
        g = self.gap
        if not any(x0 - g <= x <= x1 + g and y0 - g <= y <= y1 + g and self.gone(x, y) for b in letter for x, y, k in _dense(b)):
            return letter
        clear = lambda x, y: self.gone(x, y)
        out = [self.crumbs(_clip(b, clear), clear) for b in letter]
        if steps < 2 or len(letter) < 2: return out   # plain lettering only needs the clearing
        layers = self.borders(letter)
        off = 0
        for n, (first, satin, bean) in enumerate(layers):
            width = 0 if bean else _width(letter[first], letter[satin])
            shape, fab, sliver = self.fabric(letter[first], off)
            gone = lambda x, y, off=off, shape=shape, sliver=sliver: self.gone(x, y, off) or shape.has(sliver, x, y)
            for i in range(first, satin + 1):
                out[i] = self.crumbs(_clip(letter[i], gone), gone)
            for path in self.edge(width or 6, off) if any(fab) else []:
                piece = []
                for p in _walk(path, 6) + [None]:
                    if p is not None and shape.has(fab, *p) and not shape.has(sliver, *p):
                        piece.append(p)
                        continue
                    if len(piece) > 1 and _length(piece) >= 30:
                        out[first] = out[first] + _run(piece, 25)
                        if satin - first > 1: out[first + 1] = out[first + 1] + _run(piece, 25)
                        out[satin] = out[satin] + (_run(piece, 25) + _run(piece[::-1], 25)[1:] + _run(piece, 25)[1:] if bean else _satin(piece, width))
                    piece = []
            if not bean:
                for i in range(first, satin): out[i] = self.covered(out[i], out[satin], shape, off)
            if n + 1 < len(layers) and letter[layers[n + 1][0]]:   # the next layer keeps the same space from this one as the font gave it
                (ax, ay), (bx, by) = [(sorted(p[0] for p in letter[i]), sorted(p[1] for p in letter[i])) for i in (first, layers[n + 1][0])]
                inset = max(bx[0] - ax[0], ax[-1] - bx[-1], by[0] - ay[0], ay[-1] - by[-1])
                off += min(90, max(width + 15, inset))
        return out

_borders = {}

def _find_borders(letter):
    layers = []; satins = set()
    for i in range(1, len(letter)):
        runs = [j for j in range(i) if j not in satins and len(letter[i]) > 3 * len(letter[j]) and _edged(letter, j, i)]
        if not runs: continue
        j = runs[-1]
        while j - 1 in runs: j -= 1   # the tack down follows the placement, so the earliest of the runs is the placement
        layers.append((j, i, False)); satins.add(i)
    last = len(letter) - 1
    if not layers and len(letter[last]) < 3 * len(letter[0]) and _edged(letter, 0, last): layers = [(0, last, True)]
    return layers

def _edged(letter, first, satin):
    """True when this really is applique: a run round a shape, and a satin border that follows that same line. A filled
    design has neither, and only gets the space cleared."""
    if not letter[first] or _median_stitch(letter[first]) > 45: return False
    run = letter[first]
    xs, ys = zip(*[(x, y) for x, y, k in run])
    g = Grid(min(xs), min(ys), max(xs), max(ys), pad=80)
    line = g.grow(g.draw([run]), 60)
    mids = [((ax + bx) / 2, (ay + by) / 2) for (ax, ay, _), (bx, by, k) in zip(letter[satin], letter[satin][1:])
            if k == 'st' and abs(bx - ax) + abs(by - ay) > 12]
    if not mids or sum(g.has(line, *p) for p in mids) < 0.5 * len(mids): return False
    # and the border has to run all the way round: a bow or a few dots near the line are decoration, not a border
    border = g.grow(g.draw([letter[satin]]), 60)
    along = []
    for (ax, ay, _), (bx, by, k) in zip(run, run[1:]):
        if k == 'st': along += [(ax + (bx - ax) * t / 4, ay + (by - ay) * t / 4) for t in range(1, 5)]
    return bool(along) and sum(g.has(border, *p) for p in along) > 0.8 * len(along)

_widths = {}

def _width(placement, satin):
    """How wide the satin border really is: its longer stitches, or the whole band when a wide one is sewn in split stitches."""
    key = mark((placement, satin))
    if key not in _widths:
        if len(_widths) > 600: _widths.clear()
        _widths[key] = _measure_width(placement, satin)
    return _widths[key]

def _measure_width(placement, satin):
    lengths = sorted(math.dist(a[:2], b[:2]) for a, b in zip(satin, satin[1:]) if b[2] == 'st')
    across = lengths[int(len(lengths) * 0.9)] if lengths else 30
    if across >= 38:
        pts = []; last = None
        for x, y, k in placement:
            if last and k == 'st':
                n = max(1, int(math.dist(last, (x, y)) // 6))
                pts += [(last[0] + (x - last[0]) * t / n, last[1] + (y - last[1]) * t / n) for t in range(n + 1)]
            last = (x, y)
        far = sorted(min(math.dist((x, y), p) for p in pts) for x, y, k in satin[::9] if k == 'st') if pts else []
        if far: across = max(across, min(70, 2 * far[int(len(far) * 0.9)]))
    return int(round(min(70, max(12, across))))

def _dense(block):
    """The stitches, with points along the long ones, so a satin line that only passes through is noticed."""
    last = None
    for x, y, k in block:
        if last and k == 'st' and abs(x - last[0]) + abs(y - last[1]) > 12:
            yield ((x + last[0]) / 2, (y + last[1]) / 2, k)
        last = (x, y)
        yield (x, y, k)

_made = {}

def channel(word, gap=GAP):
    """The Channel round these letters where they are now; the same one again while nothing about them has moved."""
    key = (gap, tuple(tuple(b) for letter in word for b in letter))
    if key not in _made:
        if len(_made) >= 12: _made.pop(next(iter(_made)))
        _made[key] = Channel(word, gap)
    return _made[key]
