#!/usr/bin/env python3
"""The console font of CP/M-68K on the Lisa 2.

    lisafont.py FONT > FONT.S

The Lisa's console cells are 9 pixels wide, 80 of them across its 720-pixel
screen, whose pixels are a little narrower than they are tall.  This writes
the font the BIOS (src/lisa/lbios.c) draws, from one of:

  mda      the IBM MDA font, 9x14, drawn for nearly the same pixels:
           VileR's remake, third_party/oldschool-pc-fonts (CC BY-SA 4.0).
           The default.
  lisa     the Lisa's own 10-pitch screen font, 9x13, TILE12R10S.F of the
           Office System and the Workshop.  It is Apple's, and not part of
           this project: it is taken from the second diskette of the Lisa
           Pascal Workshop 3.0, downloaded from Bitsavers into build/cache
           and checked by its SHA-256.
  x11      the X11 font of the Mac's console (src/bios/font.s), 6 pixels
           wide, drawn 9 wide: columns 0, 2 and 4 doubled.
  FILE.s   another Mac console font, as tools/mkmacfont.py makes them
           (build/font/monaco.s for LISAFONT=monaco), drawn 9 wide the same way.
  FILE.otb another bitmap font in OpenType, as mda.

The table (AS68): _fonth, the rows of a glyph; _cellh, the rows of a cell;
_font, the 192 glyphs of ISO 8859-1 the BIOS has, $20-$7E, a glyph for the
characters it has none for (at $7F), and $A0-$FF, each _fonth words, the 9
pixels of a row in bits 15-7.  A character the font lacks is drawn as its
letter without the accent, if the font has that, or as the glyph for none.
"""
import hashlib, os, struct, sys, unicodedata, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'build', 'cache')
MDA = os.path.join(ROOT, 'third_party', 'oldschool-pc-fonts', 'BmPlus_IBM_MDA.otb')
X11 = os.path.join(ROOT, 'src', 'bios', 'font.s')
W = 9
CHARS = list(range(0x20, 0x80)) + list(range(0xa0, 0x100))
NONE = 0x7f                 # the slot of the glyph for none

# The Lisa font: the diskette, from Bitsavers (its mirror first: Bitsavers
# itself refuses some programs), and the font in its font.lib
WORKSHOP = '688-0037_Pascal_Workshop_3.0_2.dc42'
WORKSHOP_SHA256 = '6c63ac47e4b6138cd0289dff6ff13f58e110a02082da15a2e67bfab8143352b4'
MIRRORS = ['https://bitsavers.mirrorservice.org/bits/Apple/Lisa/workshop_3.0/',
           'https://bitsavers.org/bits/Apple/Lisa/workshop_3.0/']
LISAFONT = 'TILE12R10S.F'


# ------------------------------------------------------------------------
# a font here: rows (the glyph's), cell (the cell's) and a dict from
# Unicode character to a list of rows, each an int of W bits, the left
# pixel in the high bit

def mac_font(path):
    """a Mac console font, AS68, 6 pixels wide (tools/mkmacfont.py): each
    row drawn 9 wide, columns 0, 2 and 4 doubled"""
    import re
    src = open(path).read()
    rows = int(re.search(r'_fonth:\s*\.dc\.w\s*(\d+)', src).group(1))
    cell = int(re.search(r'_cellh:\s*\.dc\.w\s*(\d+)', src).group(1))
    wide = []
    for b in range(64):
        w = 0
        for i in range(6):
            n = (b >> (5 - i)) & 1
            w = (w << 1) | n
            if i % 2 == 0:
                w = (w << 1) | n
        wide.append(w)
    glyphs = {}
    for line in src.split('\n'):
        m = re.match(r'\s*\.dc\.b\s+(.*?)\s*\*\s*\$([0-9a-f]+)', line)
        if m:
            c = int(m.group(2), 16)
            g = [wide[(int(b.strip()[1:], 16) >> 2) & 0x3f] for b in m.group(1).split(',')]
            glyphs[NONE if c == 0x7f else chr(c)] = g
    return rows, cell, glyphs


def otb_font(path):
    """a bitmap font in OpenType (EBLC/EBDT), one strike, 1 bit deep, as
    the Oldschool PC Font Pack's: index format 2 (all glyphs the same size)
    and image format 5 (bit aligned, metrics in the index)"""
    d = open(path, 'rb').read()
    n = struct.unpack('>H', d[4:6])[0]
    tables = {}
    for i in range(n):
        tag, _, off, ln = struct.unpack('>4sIII', d[12 + 16 * i:28 + 16 * i])
        tables[tag.decode()] = d[off:off + ln]
    cmap = cmap4(tables['cmap'])
    eblc, ebdt = tables['EBLC'], tables['EBDT']
    if struct.unpack('>I', eblc[4:8])[0] != 1:
        raise SystemExit(f'{path}: more than one strike')
    arr, _, nsub = struct.unpack('>III', eblc[8:20])
    asc = struct.unpack('>b', eblc[24:25])[0]          # hori.ascender
    bydesc = struct.unpack('>b', eblc[25:26])[0]       # hori.descender
    rows = asc - bydesc
    gid = {}
    for i in range(nsub):
        first, last, add = struct.unpack('>HHI', eblc[arr + 8 * i:arr + 8 * i + 8])
        o = arr + add
        ifmt, imgfmt, imgoff = struct.unpack('>HHI', eblc[o:o + 8])
        if (ifmt, imgfmt) != (2, 5):
            raise SystemExit(f'{path}: index format {ifmt}, image format {imgfmt}')
        size = struct.unpack('>I', eblc[o + 8:o + 12])[0]
        h, w, bx, by = struct.unpack('>BBbb', eblc[o + 12:o + 16])
        for g in range(first, last + 1):
            gid[g] = (imgoff + (g - first) * size, h, w, bx, by)
    if any(w + bx > W for _, _, w, bx, _ in gid.values()):
        raise SystemExit(f'{path}: glyphs wider than {W} pixels')
    glyphs = {}
    for ch, g in cmap.items():
        if g not in gid:
            continue
        off, h, w, bx, by = gid[g]
        bits = int.from_bytes(ebdt[off:off + (h * w + 7) // 8], 'big')
        nbits = ((h * w + 7) // 8) * 8
        out = [0] * rows
        for y in range(h):
            r = (bits >> (nbits - (y + 1) * w)) & ((1 << w) - 1)
            yy = asc - by + y
            if 0 <= yy < rows:
                out[yy] = r << (W - w - bx)
        glyphs[ch] = out
    glyphs[NONE] = glyphs.get('▒')         # a shaded block
    # the rows the characters use, and one more between lines: the strike
    # of the MDA font has 16, 13 used, in the 14 of the MDA's cell
    used = [y for y in range(rows)
            if any(glyphs[chr(c)][y] for c in CHARS if chr(c) in glyphs)]
    top, bottom = used[0], used[-1] + 1
    glyphs = {k: g[top:bottom] for k, g in glyphs.items() if g}
    return bottom - top, bottom - top + 1, glyphs


def cmap4(t):
    """the format 4 subtable of a cmap, Unicode BMP: char -> glyph id"""
    n = struct.unpack('>H', t[2:4])[0]
    for i in range(n):
        plat, enc, off = struct.unpack('>HHI', t[4 + 8 * i:12 + 8 * i])
        if (plat, enc) in ((3, 1), (0, 3)) and struct.unpack('>H', t[off:off + 2])[0] == 4:
            break
    else:
        raise SystemExit('no Unicode cmap of format 4')
    segx2 = struct.unpack('>H', t[off + 6:off + 8])[0]
    seg = segx2 // 2
    ends = struct.unpack('>%dH' % seg, t[off + 14:off + 14 + segx2])
    p = off + 16 + segx2
    starts = struct.unpack('>%dH' % seg, t[p:p + segx2])
    deltas = struct.unpack('>%dh' % seg, t[p + segx2:p + 2 * segx2])
    ranges = struct.unpack('>%dH' % seg, t[p + 2 * segx2:p + 3 * segx2])
    m = {}
    for i in range(seg):
        for c in range(starts[i], ends[i] + 1):
            if c == 0xffff:
                continue
            if ranges[i] == 0:
                g = (c + deltas[i]) & 0xffff
            else:
                a = p + 2 * segx2 + 2 * i + ranges[i] + 2 * (c - starts[i])
                g = struct.unpack('>H', t[a:a + 2])[0]
                if g:
                    g = (g + deltas[i]) & 0xffff
            if g:
                m[chr(c)] = g
    return m


# ------------------------------------------------------------------------
# the Lisa's font, from font.lib on a Workshop diskette

def fetch():
    path = os.path.join(CACHE, WORKSHOP)
    if os.path.exists(path) and sha256(path) == WORKSHOP_SHA256:
        return path
    os.makedirs(CACHE, exist_ok=True)
    for m in MIRRORS:
        print(f'{WORKSHOP}: downloading from {m}', file=sys.stderr)
        try:
            req = urllib.request.Request(m + WORKSHOP, headers={'User-Agent': 'cpm68mac-build'})
            data = urllib.request.urlopen(req, timeout=120).read()
        except OSError as e:
            print(f'  {e}', file=sys.stderr)
            continue
        if hashlib.sha256(data).hexdigest() != WORKSHOP_SHA256:
            print('  not the SHA-256 expected', file=sys.stderr)
            continue
        open(path + '.tmp', 'wb').write(data)
        os.replace(path + '.tmp', path)
        return path
    raise SystemExit(f'{WORKSHOP}: could not download it')


def sha256(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def lisa_file(dc42, name):
    """the file of a Lisa diskette that holds the bytes name: its blocks
    are those whose tag has its file id (bytes 4-5), in the order of the
    page number in the file (bytes 6-7)"""
    d = open(dc42, 'rb').read()
    n, t = struct.unpack('>II', d[64:72])
    data, tags = d[84:84 + n], d[84 + n:84 + n + t]
    ts = t // (n // 512)
    blocks = [(data[i * 512:(i + 1) * 512], tags[i * ts:(i + 1) * ts]) for i in range(n // 512)]
    fid = [t[4:6] for b, t in blocks if name in b]
    if not fid:
        raise SystemExit(f'{dc42}: no {name}')
    pages = {int.from_bytes(t[6:8], 'big'): b for b, t in blocks if t[4:6] == fid[0]}
    if sorted(pages) != list(range(len(pages))):
        raise SystemExit(f'{dc42}: pages of the file missing')
    return b''.join(pages[k] for k in sorted(pages))


def font_lib(lib, want):
    """a font of font.lib, decompressed: a Mac FONT resource.  The format
    is Kreative Software's "Apple Lisa Font Format" (Rebecca Bettencourt)"""
    hl = struct.unpack('>H', lib[0:2])[0] * 2
    cnt = struct.unpack('>H', lib[2:4])[0]
    p = 4
    for _ in range(cnt):
        n = lib[p]
        name = lib[p + 1:p + 1 + n].decode('latin-1')
        p += 1 + n + ((1 + n) & 1)
        ds, de = [x * 2 + hl + 4 for x in struct.unpack('>II', lib[p:p + 8])]
        p += 16
        if name == want:
            break
    else:
        raise SystemExit(f'no {want} in font.lib')
    f = lib[ds:de]
    if not f[1] & 0x80:
        return f
    cl, dl = struct.unpack('>II', f[2:10])
    j = bytearray(2 + ((dl + 7) & ~7))
    j[0], j[1] = f[0], f[1] ^ 0x80
    j[2:2 + cl] = f[10:10 + cl]
    cp, dp = 2 + cl, len(j)
    while cp > 2 and dp > 2:            # backwards: a set bit is a zero
        cp -= 1
        rc = j[cp] | 0x100
        while rc >> 1:
            dp -= 1
            if rc & 1:
                j[dp] = 0
            else:
                cp -= 1
                j[dp] = j[cp]
            rc >>= 1
    rw = struct.unpack('>H', j[0x18:0x1a])[0] * 2
    h = struct.unpack('>H', j[0x0e:0x10])[0]
    for i in range(0x1a + rw, 0x1a + rw * h):   # each row XOR the one above
        j[i] ^= j[i - rw]
    return bytes(j[:dl + 2])


def nfnt_font(f):
    """a Mac FONT resource of a fixed-width font, at most 9 pixels; its
    characters are the Lisa's, Mac Roman up to $D8"""
    (_, first, last, _, kern, _, _, h, owt, asc, desc, lead, rw) = \
        struct.unpack('>HHHHhhHHHHHHH', f[:26])
    rw *= 2
    bm = f[26:26 + rw * h]
    nloc = last - first + 3
    loc = struct.unpack('>%dH' % nloc, f[26 + rw * h:26 + rw * h + 2 * nloc])
    o = 16 + owt * 2
    glyphs = {}
    for c in range(first, last + 2):
        off, w = f[o + 2 * (c - first)], f[o + 2 * (c - first) + 1]
        if (off, w) == (255, 255):
            continue
        x0, x1 = loc[c - first], loc[c - first + 1]
        if off + kern + x1 - x0 > W:
            raise SystemExit(f'character {c:#x} wider than {W} pixels')
        g = []
        for y in range(h):
            r = 0
            for x in range(x0, x1):
                r = (r << 1) | ((bm[y * rw + x // 8] >> (7 - x % 8)) & 1)
            g.append(r << (W - (off + kern) - (x1 - x0)))
        if c == last + 1:
            glyphs[NONE] = g                    # the font's own, for none
        else:
            glyphs[bytes([c]).decode('mac_roman')] = g
    return h, h + 1, glyphs


def lisa_font():
    return nfnt_font(font_lib(lisa_file(fetch(), LISAFONT.encode()), LISAFONT))


# ------------------------------------------------------------------------

def table(rows, cell, glyphs, source):
    out = ['*\tGenerated by tools/lisafont.py from %s, do not edit' % source,
           '\t.data', '\t.globl\t_font,_fonth,_cellh',
           '_fonth:\t.dc.w\t%d' % rows, '_cellh:\t.dc.w\t%d' % cell, '_font:']
    blank, lacking = [0] * rows, []
    for c in CHARS:
        ch = chr(c)
        if c == NONE:
            g = glyphs.get(NONE) or blank
        elif c == 0xa0:
            g = glyphs.get(ch) or glyphs.get(' ') or blank
        else:
            g = glyphs.get(ch)
            if g is None:
                base = unicodedata.normalize('NFD', ch)[0]
                g = glyphs.get(base) if base != ch else None
                lacking.append(ch + ('>' + base if g else ''))
                if g is None:
                    g = glyphs.get(NONE) or blank
        out.append('\t.dc.w\t' + ','.join('$%04x' % ((r << 7) & 0xffff) for r in g[:rows])
                   + '\t* $%02x' % c)
    out.append('\t.end')
    if lacking:
        print('%s: drawn without the accent or as none: %s' % (source, ' '.join(lacking)),
              file=sys.stderr)
    return '\n'.join(out)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    a = sys.argv[1]
    if a == 'mda':
        f, src = otb_font(MDA), 'the IBM MDA font of the Oldschool PC Font Pack (VileR, CC BY-SA 4.0)'
    elif a == 'lisa':
        f, src = lisa_font(), 'the Lisa\'s %s, of %s' % (LISAFONT, WORKSHOP)
    elif a == 'x11':
        f, src = mac_font(X11), os.path.relpath(X11, ROOT) + ', drawn 9 wide'
    elif a.endswith('.otb'):
        f, src = otb_font(a), a
    elif a.endswith('.s'):
        f, src = mac_font(a), a + ', drawn 9 wide'
    else:
        raise SystemExit(__doc__)
    print(table(*f, src))


if __name__ == '__main__':
    main()
