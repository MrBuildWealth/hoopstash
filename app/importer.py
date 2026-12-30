#!/usr/bin/python3
"""Find the letters inside a font folder or zip someone bought. Sources are only ever read."""
import os, re, io, zipfile, collections
import makename as m

MAX_FILE = 4_000_000; MAX_FILES = 20000
OTHER = {'bx', 'pes', 'exp', 'jef', 'hus', 'vp3', 'xxx', 'pec', 'emb', 'ttf', 'otf'}
NAMES = {'ampersand': '&', 'amp': '&', 'apostrophe': "'", 'apost': "'", 'comma': ',', 'dash': '-', 'hyphen': '-', 'minus': '-',
         'period': '.', 'dot': '.', 'exclamation': '!', 'exclam': '!', 'exclamationmark': '!', 'question': '?', 'quest': '?', 'questionmark': '?',
         'quotes': '"', 'quote': '"', 'quoates': '"', 'slash': '/', 'forwardslash': '/', 'backslash': '\\', 'hashtag': '#', 'hatchtag': '#', 'hash': '#', 'pound': '#',
         'plus': '+', 'percent': '%', 'dollar': '$', 'at': '@', 'star': '*', 'asterisk': '*', 'equal': '=', 'equals': '=', 'colon': ':', 'semicolon': ';',
         'leftparenthesis': '(', 'rightparenthesis': ')', 'leftparen': '(', 'rightparen': ')', 'openparenthesis': '(', 'closeparenthesis': ')',
         'underscore': '_', 'amperstand': '&', 'peiod': '.', 'quotationmark': '"', 'quatations': '"', 'quotation': '"',
         'parenthesisleft': '(', 'parenthesisright': ')', 'tilde': '~', 'caret': '^', 'pipe': '|', 'lessthan': '<', 'greaterthan': '>',
         'tail': '\ue200',   # the swoosh a baseball script sits on
         'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9'}
SIZE = re.compile(r'(?<![a-z\d])?(\d+\s*(?:[.ap]|-)\s*\d+|\.\d+|-\d+|\d+)\s*-?\s*(?:inches|inch|in(?![a-z])|")', re.I)
# inside file names the number can follow letters directly: "SampleFont2.5inLower"
FSIZE = re.compile(r'(\d+[.ap]\d+|\d+-\d+|\.\d+|-\d+|\d+)\s*(?:inches|inch|in|")', re.I)
MM = re.compile(r'\d+(?:\.\d+)?\s*(?:mm|cm)', re.I)
SIZED = re.compile(r'(?<![a-z])sizes?[ _-]*(\d*\.?\d+)\s*$', re.I)   # a folder called "SIZES 2.5" means 2.5 inches
GENERIC = re.compile(r'(?<![a-z])(dst|dsts|digits|punct|punctuation|numbers?|letters?|upper|lower|uppercase|lowercase|capitals?|caps|files?|formats?|sizes?|abc|123|alt)(?![a-z])', re.I)

def inches(tok):
    t = re.sub(r'\s', '', tok).replace('a', '.').replace('p', '.').replace('-', '.')
    if t.startswith('.'): t = '0' + t
    try: v = float(t)
    except ValueError: return None
    return v if 0.1 <= v <= 20 else None

WXH = re.compile(r'\d+(?:\.\d+)?\s*(?:inches|inch|in)?\s*[x×]\s*\d+(?:\.\d+)?', re.I)   # "1.5x1.3 inch": a picture's measurements

def spelled(part):
    part = re.sub(r'(?i)three[ _-]*(fourths?|quarters?)(?=[ _-]*in)', '0.75', part)
    part = re.sub(r'(?i)(?<![a-z])(one[ _-]*)?quarter(?=[ _-]*in)', '0.25', part)
    return re.sub(r'(?i)(?<![a-z])(one[ _-]*)?half(?=[ _-]*in)', '0.5', part)

DAMAGED = 'That zip is damaged or is not really a zip. Download it again.'

def opened(source):
    """A zip, or None when it is broken: one bad pack inside must not lose the rest."""
    try: return zipfile.ZipFile(source)
    except Exception: return None

def inside(z, i):
    try: return opened(io.BytesIO(z.read(i)))
    except Exception: return None

def files(source):
    """(path parts, name, reader) for every file, without unpacking anything to disk."""
    def from_zip(z, prefix, depth):
        for i in z.infolist():
            parts = [p for p in i.filename.split('/') if p not in ('', '.', '..')]
            if i.is_dir() or not parts or '__MACOSX' in parts or parts[-1].startswith('._') or i.file_size > 60_000_000: continue
            if parts[-1].lower().endswith('.zip') and depth < 2:
                z2 = inside(z, i)
                if z2: yield from from_zip(z2, prefix + parts[:-1] + [parts[-1][:-4]], depth + 1)
            else:
                yield prefix + parts[:-1], parts[-1], (lambda i=i, z=z: z.read(i))
    if os.path.isfile(source):
        if not source.lower().endswith('.zip'): raise ValueError('Drop a folder or a .zip file.')
        z = opened(source)
        if not z: raise ValueError(DAMAGED)
        yield from from_zip(z, [os.path.basename(source)[:-4]], 0)
        return
    top = os.path.basename(source.rstrip('/'))
    for d, dn, fn in os.walk(source):
        dn[:] = sorted(x for x in dn if not x.startswith('.') and x != '__MACOSX' and not x.endswith('.app'))
        rel = os.path.relpath(d, source)
        parts = [top] + ([] if rel == '.' else rel.split(os.sep))
        for f in sorted(fn):
            p = os.path.join(d, f)
            if f.startswith('.') or os.path.islink(p): continue
            if f.lower().endswith('.zip') and os.path.getsize(p) < 200_000_000:
                z = opened(p)
                if z: yield from from_zip(z, parts + [f[:-4]], 1)
            else:
                yield parts, f, (lambda p=p: open(p, 'rb').read())

def residual(part):
    """What is left of a folder name once sizes and words like "DST" are gone."""
    s = MM.sub(' ', part)
    s = FSIZE.sub(' ', s)
    s = GENERIC.sub(' ', s.replace('_', ' '))
    s = re.sub(r'(?<![\w.])\d*\.?\d+(?![\w.])', ' ', s)     # bare sizes: "0.25", "1.0 - 4.0"
    return ' '.join(re.sub(r'[-–()\[\],]+', ' ', s).split())

def folder_size(parts):
    for part in reversed(parts):
        t = SIZED.search(part) or FSIZE.search(MM.sub(' ', part))
        if t and inches(t.group(1)): return inches(t.group(1))
        if re.fullmatch(r'\s*\d+\.\d+\s*', part) and inches(part): return inches(part)
    return None

def shared(stems, end=False):
    """A prefix (or suffix) that nearly every file name carries, like the font's own name."""
    if len(stems) < 5: return ''
    s = [x[::-1] for x in stems] if end else stems
    out = ''
    while True:
        nxt = collections.Counter(x[len(out)] for x in s if x.startswith(out) and len(x) > len(out) + 1)
        if not nxt: break
        ch, n = nxt.most_common(1)[0]
        if n < 0.8 * len(s): break
        out += ch
    out = out[::-1] if end else out
    return out if len(out) >= 3 else ''

def unframed(stems):
    """Names like "A_Gothic_2in_Shop": drop the words nearly every file carries, keep the letter."""
    words = [[w for w in s.split('_') if w] for s in stems]
    if len(words) < 5: return stems
    n = collections.Counter(w for ws in words for w in set(ws))
    return ['_'.join(w for w in ws if n[w] < 0.8 * len(words)) for ws in words]

def character(tok, hint):
    """Which letter a trimmed file name stands for, or None."""
    t = tok.strip()
    if len(t) > 1: t = t.strip(' _-') or t
    if t == '': return '.'            # a file literally called ".dst"
    m_ = re.fullmatch(r'(?:cap|upper(?:case)?|uc)[ _-]?([A-Za-z])', t, re.I)
    if m_: return m_.group(1).upper()
    m_ = re.fullmatch(r'(?:low|lower(?:case)?|lc)[ _-]?([A-Za-z])', t, re.I) or re.fullmatch(r'([A-Za-z])[ _-](?:low|lower|lc)', t, re.I)
    if m_: return m_.group(1).lower()
    m_ = re.fullmatch(r'([A-Za-z])[ _-](?:cap|upper|uc)', t, re.I)
    if m_: return m_.group(1).upper()
    t = re.sub(r'^pun(?:ct)?[ _-]?', '', t, flags=re.I) if len(t) > 3 else t
    if len(t) == 1:
        if t.isalpha() and hint: return t.lower() if hint == 'lower' else t.upper()
        return t if 32 < ord(t) < 127 else None
    if len(t) == 2 and t[0].isalpha():
        if t[1] == 'U' or (t[1] == 'u' and t[0].isupper()): return t[0].upper()
        if t[1] in 'lr' and t[0].isupper(): return chr((0xE000 if t[1] == 'l' else 0xE100) + ord(t[0]))
        if t[0] == t[1] and t.islower(): return t[0]      # "vv" = lower case v
    return NAMES.get(re.sub(r'[ _-]', '', t).lower())

def scan(source):
    """{font key: {'title', 'glyphs': {size: {char: bytes}}}} plus what else was in there."""
    groups = collections.defaultdict(list); other = collections.Counter(); seen = 0
    for parts, name, data in files(source):
        ext = name.rsplit('.', 1)[-1].lower()
        if ext != 'dst':
            if ext in OTHER: other[ext.upper()] += 1
            continue
        seen += 1
        parts = [spelled(p) for p in parts]
        if WXH.search(name) and len(WXH.sub('', name[:-4]).strip(' _-')) > 2: continue
        if seen > MAX_FILES: raise ValueError('That folder is too big. Pick just the folder or zip for one font.')
        key = tuple(dict.fromkeys(r for r in (residual(p) for p in parts) if r))
        groups[key].append((parts, name[:-4], data))
    fonts = {}
    for key, items in sorted(groups.items()):
        # take the size off every file name first, then whatever text they all share
        trimmed = []
        for parts, stem, data in items:
            found = [x for x in FSIZE.finditer(MM.sub(' ', stem)) if inches(x.group(1))]
            size = inches(found[-1].group(1)) if found else None
            bare = MM.sub('', stem)
            if found: bare = bare[:found[-1].start()] + bare[found[-1].end():]
            if stem and len(stem) > 1: bare = bare.strip(' _-') if len(bare.strip(' _-')) else bare
            trimmed.append((parts, bare, size or folder_size(parts), data))
        stems = [t[1] for t in trimmed]
        for framed in (False, True):
            if framed: toks = unframed(stems)
            else:
                pre = shared(stems); suf = shared(stems, True); toks = []
                for bare in stems:
                    tok = bare[len(pre):] if pre and bare.startswith(pre) else bare
                    toks.append(tok[:-len(suf)] if suf and tok.endswith(suf) else tok)
            sizes = collections.defaultdict(dict); hit = 0
            for (parts, _, size, data), tok in zip(trimmed, toks):
                last = parts[-1].lower() if parts else ''
                hint = 'lower' if re.search(r'(?<![a-z])(lower|lowercase|lc)(?![a-z])', last) else 'upper' if re.search(r'(?<![a-z])(upper|uppercase|caps?)(?![a-z])', last) else None
                c = character(tok, hint)
                if not c: continue
                try: raw = data()
                except Exception: continue   # one damaged letter does not lose the font
                if not 512 < len(raw) < MAX_FILE: continue
                hit += 1
                sizes[size].setdefault(c, raw)
            if hit >= 0.5 * len(items): break
        chars = set().union(*sizes.values()) if sizes else set()
        if len(chars) >= 5 and hit >= 0.5 * len(items):
            title = key[-1] if key else ''
            fonts['/'.join(key) or title] = {'title': title, 'glyphs': dict(sizes), 'left': len(items) - hit}
    if len(fonts) == 1:   # one font: the name of what was dropped is the best suggestion
        f = next(iter(fonts.values())); base = os.path.basename(source.rstrip('/'))
        base = base[:-4] if base.lower().endswith('.zip') else base
        tidy = re.sub(r'(?i)(?:[ _-]*(?:dst|exp|hus|jef|pes|vp3|xxx|bx|formats?|files?))+$', '', base)
        f['title'] = ' '.join(residual(tidy).split()) or f['title']
    for f in fonts.values(): f['title'] = clean_name(f['title']) or 'My font'
    return fonts, seen, other

def why_nothing(seen, other):
    if seen: return 'There are %d design files in there, but their names are not letters or numbers, so it looks like pictures or designs, not a font.' % seen
    if other:
        return ('No DST files in there. It only has %s files. DST files are needed: download the DST version from the seller, or ask them for it.'
                % ', '.join(sorted(other)))
    return 'No embroidery files in there.'

def clean_name(name):
    return ''.join(c for c in name if c not in '/\\:*?"<>|' and ord(c) >= 32).strip('. ')[:60]

def install(font, dest):
    """Copy one scanned font to <dest>/<size>/<codepoint>.dst. Returns the number of sizes."""
    done = 0
    for size, glyphs in font['glyphs'].items():
        tmp = os.path.join(dest, 'new'); os.makedirs(tmp, exist_ok=True)
        for c, raw in glyphs.items():
            with open(os.path.join(tmp, '%04X.dst' % ord(c)), 'wb') as f: f.write(raw)
        for f in os.listdir(tmp):   # drop anything that has no stitches
            try: ok = bool(m.read(os.path.join(tmp, f)))
            except Exception: ok = False
            if not ok: os.replace(os.path.join(tmp, f), os.path.join(tmp, f + '.unreadable'))
        if size is None:
            size = round(m.Font(tmp).cap / 254, 1)
        label = '%g in' % size
        while os.path.exists(os.path.join(dest, label)): label = label.replace(' in', ' b in') if ' b' not in label else label + ' 2'
        os.rename(tmp, os.path.join(dest, label)); done += 1
    return done
