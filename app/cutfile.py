"""The cut file for a cutting machine: each applique piece of fabric, drawn from its own placement line, so the fabric can
be cut before it goes on and nothing has to be trimmed after the tack down. SVG, 72 to the inch (what Cricut Design Space reads),
one colour for each fabric. A letter cut away round a word gets the same new shape here."""
import cutout

SLIT = 7          # the machine's way from one outline to the next must not be cut: gaps narrower than twice this are fabric
NEAR = 6          # units (0.1 mm): a placement run that goes round twice reads as one line
CRUMB = 2000      # square units (20 mm2): a smaller piece of fabric is nothing to cut
PEEP = 300        # a hole in a letter down to 3 mm2 is still cut: the shirt has to show there
FABRICS = ['#1f6f8b', '#c0392b', '#2a9d5c', '#e07a1f', '#8e44ad', '#111111', '#d6488a', '#7a4b12']

def pieces(letter, steps, channels=()):
    """One letter or design, as it was before any cutting: [(layer, its outlines)] for each fabric it takes."""
    if steps < 2 or len(letter) < 2: return []
    layers = cutout.Channel.borders(None, letter)
    touched = []
    for c in channels:
        x0, y0, x1, y1 = c.box; g = c.gap
        if any(x0 - g <= x <= x1 + g and y0 - g <= y <= y1 + g and c.gone(x, y) for b in letter for x, y, k in cutout._dense(b)):
            touched.append(c)
    off = [0] * len(touched); found = []; used = set()
    for n, (first, satin, bean) in enumerate(layers):
        width = 0 if bean else cutout._width(letter[first], letter[satin])
        if not letter[first]: continue
        xs, ys = zip(*[(x, y) for x, y, k in letter[first]])
        grid = cutout.Grid(min(xs), min(ys), max(xs), max(ys), pad=40)
        def within(line):
            return grid.closed(grid.grow(grid.inside(grid.grow(line, NEAR), 2 * NEAR + 3 * cutout.DOT), NEAR), SLIT)
        drawn = grid.draw([letter[first]])
        region = within(drawn)
        # a stretch of the placement run with no border over it is only the machine on its way somewhere: leave it out of the shape
        under = grid.grow(grid.draw([letter[satin]]), 10)
        bare = within([d & u for d, u in zip(drawn, under)])
        if _dots(bare) > 0.85 * _dots(region): region = bare
        for i, c in enumerate(touched):
            _, _, sliver = c.fabric(letter[first], off[i])
            shape = c.fabric(letter[first], off[i])[0]
            edge = c.grid.filled(c.grid.grow(c.away(off[i]), (width or 6) / 2.0))   # the new placement line runs here
            wide = c.grid.grow(edge, 25)
            for j in range(grid.h):
                y = grid.y0 + j * cutout.DOT; row = region[j]; v = row
                while v:
                    low = v & -v; v ^= low; x = grid.x0 + (low.bit_length() - 1) * cutout.DOT
                    if c.grid.has(edge, x, y) or (any(sliver) and shape.has(sliver, x, y)): row &= ~low
                region[j] = row
            sound = grid.grow(_shrunk(grid, region, 8), 8)   # no thin spikes along the new edge
            along = [sum(1 << i for i in range(grid.w) if c.grid.has(wide, grid.x0 + i * cutout.DOT, grid.y0 + j * cutout.DOT)) for j in range(grid.h)]
            region = [r & (s | ~a) for r, s, a in zip(region, sound, along)]
        loops = [_simple(cutout._smooth(p, 2), 1.5) for p in grid.contours(region) if len(p) > 8]
        loops = [p for p in loops if len(p) > 3]
        loops = [p for p in loops if abs(_area(p)) >= (PEEP if sum(_within(p[0], q) for q in loops if q is not p) % 2 else CRUMB)]
        # two borders in two colours on one shape are still one piece of fabric
        if loops and first not in used and not any(_same(loops, other) for _, other in found): found.append((len(found), loops))
        used.add(first)
        if n + 1 < len(layers) and letter[layers[n + 1][0]]:   # the next fabric sits back the way Channel.cut pushed it
            (ax, ay), (bx, by) = [(sorted(p[0] for p in letter[i]), sorted(p[1] for p in letter[i])) for i in (first, layers[n + 1][0])]
            inset = max(bx[0] - ax[0], ax[-1] - bx[-1], by[0] - ay[0], ay[-1] - by[-1])
            off = [o + min(90, max(width + 15, inset)) for o in off]
    return found

def _same(a, b):
    def size(loops):
        xs = [x for p in loops for x, _ in p]; ys = [y for p in loops for _, y in p]
        return min(xs), min(ys), max(xs), max(ys), sum(abs(_area(p)) for p in loops)
    x, y = size(a), size(b)
    return all(abs(m - n) <= 12 for m, n in zip(x[:4], y[:4])) and abs(x[4] - y[4]) <= 0.07 * max(x[4], y[4])

def _dots(m):
    return sum(bin(v).count('1') for v in m)

def _shrunk(grid, m, units):
    return [~v & grid.all for v in grid.grow([~v & grid.all for v in m], units)]

MAT = 2920        # units: what fits across a 12 inch mat
GAP = 30          # between two pieces

def _packed(made):
    """Each piece moved up beside the last, in reading order, a fabric at a time, so little is wasted."""
    out = []; top = 0
    for g in sorted(dict.fromkeys(g for g, _ in made), key=lambda g: g[1]):
        x = 0; tall = 0
        here = sorted((loops for k, loops in made if k == g), key=lambda loops: (-max(y for p in loops for _, y in p) // 300, min(x_ for p in loops for x_, _ in p)))
        for loops in here:
            xs = [a for p in loops for a, _ in p]; ys = [b for p in loops for _, b in p]
            w, h = max(xs) - min(xs), max(ys) - min(ys)
            if x and x + w > MAT: top -= tall + GAP; x = 0; tall = 0
            dx, dy = x - min(xs), top - max(ys)
            out.append((g, [[(a + dx, b + dy) for a, b in p] for p in loops]))
            x += w + GAP; tall = max(tall, h)
        top -= tall + 2 * GAP
    return out

def _area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2.0

def _simple(p, far):
    """The same line with the points it does not need left out."""
    if len(p) < 3: return p
    keep = {0, len(p) - 1, len(p) // 2}
    todo = [(0, len(p) // 2), (len(p) // 2, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        (ax, ay), (bx, by) = p[a], p[b]; dx, dy = bx - ax, by - ay; d = (dx * dx + dy * dy) ** 0.5
        worst, at = 0.0, None
        for i in range(a + 1, b):
            x, y = p[i]
            off = abs(dx * (y - ay) - dy * (x - ax)) / d if d else ((x - ax) ** 2 + (y - ay) ** 2) ** 0.5
            if off > worst: worst, at = off, i
        if at is not None and worst > far:
            keep.add(at); todo += [(a, at), (at, b)]
    return [p[i] for i in sorted(keep)]

def _within(point, loop):
    x, y = point; inside = False
    for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]):
        if (ay > y) != (by > y) and x < ax + (bx - ax) * (y - ay) / (by - ay): inside = not inside
    return inside

def draw(cloth):
    """cloth: [{'group', 'letter', 'steps', 'channels', 'shift'}]. Returns (svg text, width mm, height mm, fabrics, pieces), or None
    when nothing in the design is applique."""
    made = []
    for c in cloth:
        dx, dy = c['shift']
        for layer, loops in pieces(c['letter'], c['steps'], c['channels']):
            made.append(((c['group'], layer), [[(x + dx, y + dy) for x, y in p] for p in loops]))
    if not made: return None
    made = _packed(made)
    points = [pt for _, loops in made for p in loops for pt in p]
    x0 = min(x for x, _ in points); x1 = max(x for x, _ in points); y0 = min(y for _, y in points); y1 = max(y for _, y in points)
    k = 72 / 254.0
    groups = list(dict.fromkeys(g for g, _ in made))
    groups.sort(key=lambda g: g[1])   # outer fabrics first, then what sits on them
    body = []; count = 0
    for n, g in enumerate(groups):
        body.append('<g fill="%s">' % FABRICS[n % len(FABRICS)])
        for group, loops in made:
            if group != g: continue
            deep = [sum(_within(p[0], q) for q in loops if q is not p) for p in loops]
            d = ''
            for p, depth in zip(loops, deep):   # outlines one way round, holes the other, so every program leaves the holes open
                q = p if (_area(p) > 0) == (depth % 2 == 0) else p[::-1]
                d += 'M' + 'L'.join('%.2f %.2f' % ((x - x0) * k, (y1 - y) * k) for x, y in q) + 'Z'
            count += sum(1 for depth in deep if depth % 2 == 0)
            body.append('<path fill-rule="evenodd" d="%s"/>' % d)
        body.append('</g>')
    w, h = (x1 - x0) * k, (y1 - y0) * k
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="%.2f" height="%.2f" viewBox="0 0 %.2f %.2f">\n%s\n</svg>\n'
            % (w, h, w, h, '\n'.join(body)))
    return text, (x1 - x0) / 10.0, (y1 - y0) / 10.0, len(groups), count
