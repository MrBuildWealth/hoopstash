"""A PDF to print: one page about the design for the machine, then the design at its real size to lay on the shirt."""
import math

PT = 72 / 254.0   # points to one unit of 0.1 mm

def _rgb(h):
    return ' '.join('%.3f' % (int(h[i:i + 2], 16) / 255.0) for i in (1, 3, 5))

def _text(x, y, size, s):
    s = s.encode('latin-1', 'replace').decode('latin-1').replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
    return 'BT /F %g Tf 0 0 0 rg %.1f %.1f Td (%s) Tj ET\n' % (size, x, y, s)

def _stitches(blocks, colours, k, ox, oy):
    out = []
    for i, b in enumerate(blocks):
        out.append('%s RG 0.35 w 1 J 1 j\n' % _rgb(colours[i % len(colours)]))
        last = None; pen = False
        for x, y, kind in b:
            if kind == 'jump': pen = False; last = (x, y); continue
            if not pen:
                sx, sy = last or (x, y)
                out.append('%.2f %.2f m\n' % (ox + sx * k, oy + sy * k)); pen = True
            out.append('%.2f %.2f l\n' % (ox + x * k, oy + y * k)); last = (x, y)
        out.append('S\n')
    return ''.join(out)

def jpeg_size(data):
    i = 2
    while i + 9 < len(data) and data[i] == 0xFF:
        if data[i + 1] in (0xC0, 0xC1, 0xC2):
            return data[i + 7] << 8 | data[i + 8], data[i + 5] << 8 | data[i + 6]
        i += 2 + (data[i + 2] << 8 | data[i + 3])
    return None

def pdf(path, pages, logo=None):
    """pages: [(width, height, drawing)]. logo: (jpeg bytes, width, height), drawn where a page says /Logo Do."""
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
    kids = []; pictures = ''
    if logo:
        data, pw, ph = logo
        objs.append('<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length %d >>\nstream\n%s\nendstream'
                    % (pw, ph, len(data), data.decode('latin-1')))
        pictures = ' /XObject << /Logo %d 0 R >>' % len(objs)
    for w, h, body in pages:
        data = body.encode('latin-1', 'replace')
        objs.append('<< /Length %d >>\nstream\n%s\nendstream' % (len(data), data.decode('latin-1')))
        objs.append('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %g %g] /Resources << /Font << /F 3 0 R >>%s >> /Contents %d 0 R >>' % (w, h, pictures, len(objs)))
        kids.append('%d 0 R' % len(objs))
    objs[1] = '<< /Type /Pages /Kids [%s] /Count %d >>' % (' '.join(kids), len(kids))
    out = bytearray(b'%PDF-1.4\n'); at = []
    for n, o in enumerate(objs, 1):
        at.append(len(out)); out += ('%d 0 obj\n%s\nendobj\n' % (n, o)).encode('latin-1', 'replace')
    x = len(out)
    out += ('xref\n0 %d\n0000000000 65535 f \n%s' % (len(objs) + 1, ''.join('%010d 00000 n \n' % a for a in at))).encode()
    out += ('trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, x)).encode()
    open(path, 'wb').write(bytes(out))

def sheet(path, title, lines, blocks, colours, names=(), steps=(), brand='', logo_jpg=None):
    xs = [x for b in blocks for x, y, k in b if k == 'st']; ys = [y for b in blocks for x, y, k in b if k == 'st']
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    w, h = (x1 - x0) * PT, (y1 - y0) * PT
    # page one: the facts and the thread order
    k = min(540 / max(1, x1 - x0), 300 / max(1, y1 - y0))
    one = _text(36, 750, 20, title) + ''.join(_text(36, 726 - 16 * i, 12, s) for i, s in enumerate(lines))
    one += _stitches(blocks, colours, k, 306 - cx * k, 500 - cy * k)
    one += _text(36, 320, 14, 'Thread order')
    # every stop is listed, however many there are: the lines close up instead of running off the page
    gap = min(15, 262.0 / max(1, len(blocks))); size = min(11, max(6, gap - 2))
    for i, b in enumerate(blocks):
        yy = 298 - gap * i
        said = (steps[i] if i < len(steps) else '')[:46]
        one += '%s rg %.1f %.1f 22 %.1f re f\n' % (_rgb(colours[i % len(colours)]), 36, yy, min(9, gap - 2)) + _text(66, yy + 1, size, '%d.  %s  -  %s  -  %s stitches' % (i + 1, (names[i] if i < len(names) and names[i] and not names[i].startswith('#') else '______________'), said, format(sum(1 for *_, kd in b if kd == 'st'), ',')))
    logo = None
    size = jpeg_size(logo_jpg) if logo_jpg else None
    if size:   # your logo, top right
        k_ = min(150.0 / size[0], 54.0 / size[1])
        one += 'q %.2f 0 0 %.2f %.2f %.2f cm /Logo Do Q\n' % (size[0] * k_, size[1] * k_, 576 - size[0] * k_, 774 - size[1] * k_)
        logo = (logo_jpg, size[0], size[1])
    if brand:
        one += _text(36, 772, 10, brand)
    pages = [(612, 792, one)]
    # then full size, on as many sheets as it takes
    pw, ph = (792, 612) if w > h else (612, 792)
    room_w, room_h = pw - 72, ph - 96
    cols = max(1, math.ceil((w - 1) / room_w)); rows = max(1, math.ceil((h - 1) / room_h))
    for r in range(rows):
        for c in range(cols):
            mid_x = x0 * PT + (room_w * c + room_w / 2 if cols > 1 else w / 2); mid_y = y1 * PT - (room_h * r + room_h / 2 if rows > 1 else h / 2)
            ox, oy = pw / 2 - mid_x, ph / 2 - mid_y   # the middle of the clipped area, so no top is cut off
            body = 'q 36 48 %g %g re W n\n' % (room_w, room_h)
            body += '0.6 G 0.4 w [4 4] 0 d %.2f 0 m %.2f %g l S 0 %.2f m %g %.2f l S [] 0 d\n' % (ox + cx * PT, ox + cx * PT, ph, oy + cy * PT, pw, oy + cy * PT)
            body += _stitches(blocks, colours, PT, ox, oy) + 'Q\n'
            body += '0 G 1 w 36 30 m 180 30 l S 36 26 m 36 34 l S 180 26 m 180 34 l S\n'
            body += _text(188, 26, 10, 'This line is 2 inches. Print at 100%% (no "fit to page"). The dashed lines cross at the middle.%s' % ('  Sheet %d of %d' % (r * cols + c + 1, rows * cols) if rows * cols > 1 else ''))
            pages.append((pw, ph, body))
    pdf(path, pages, logo)
