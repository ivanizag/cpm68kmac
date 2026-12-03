#!/usr/bin/env python3
"""Make the console font from a classic Mac bitmap font, Monaco 9 by default.

Apple's fonts are not part of this project, so the default build uses the
public-domain X11 font in src/bios/font.s.  To build with Monaco 9 instead,
take it from a System disk or System file you own:

    python3 tools/mkmacfont.py SYSTEM.DSK build/monaco.s
    ./dmake clean
    ./dmake FONT=build/monaco.s

SYSTEM.DSK can be a raw 400K/800K disk image holding a System file (for
example the System 4.1 or 6.0 disks), a System resource fork copied out with
`hcopy -r`, or a MacBinary file.  The script looks for resource forks in it
directly, so the fork must be stored in one piece, which it almost always is
on a floppy.

Options:
    --list         show the FONT resources found and exit
    --id N         use FONT resource N (family * 128 + size; Monaco 9 = 521)
    --cell N       text line height in pixels (default: the font's height
                   plus its leading; Monaco 9 gives 11)

The glyphs must be at most 6 pixels wide: the console is 80 columns of 6.
"""
import argparse, struct, sys

MONACO9 = 4 * 128 + 9


def forks(d):
    """Yield (base, typelist, namelist, database) for each resource fork."""
    for base in range(0, len(d) - 16, 2):
        doff, moff, dlen, mlen = struct.unpack_from('>IIII', d, base)
        if doff != 256 or moff != doff + dlen or not 30 <= mlen < 0x10000:
            continue
        m = base + moff
        if m + mlen > len(d) or d[m:m + 16] not in (d[base:base + 16], bytes(16)):
            continue
        tl, nl = struct.unpack_from('>HH', d, m + 24)
        yield base + doff, m + tl, m + nl


def fonts(d):
    """Map FONT id -> (name, bytes) over all resource forks found."""
    found = {}
    for data, tl, nl in forks(d):
        ntypes = struct.unpack_from('>h', d, tl)[0] + 1
        if not 0 < ntypes < 200:
            continue
        for t in range(ntypes):
            rtype, n, roff = struct.unpack_from('>4shH', d, tl + 2 + 8 * t)
            if rtype != b'FONT':
                continue
            for r in range(n + 1):
                rid, noff, off = struct.unpack_from('>hhI', d, tl + roff + 12 * r)
                off &= 0xffffff
                name = ''
                if noff != -1:
                    ln = d[nl + noff]
                    name = d[nl + noff + 1:nl + noff + 1 + ln].decode('mac_roman')
                ln = struct.unpack_from('>I', d, data + off)[0]
                found.setdefault(rid, (name, d[data + off + 4:data + off + 4 + ln]))
    return found


CODES = list(range(0x20, 0x7f)) + list(range(0xa0, 0x100))


def macroman(code):
    """The Mac Roman code of ISO 8859-1 character code, or None."""
    try:
        return bytes([code]).decode('latin-1').encode('mac_roman')[0]
    except UnicodeEncodeError:
        return None


def glyphs(f, cell):
    """Return (rows, cell, {code: [row bits]}) for the ISO 8859-1 codes in
    CODES, taken from the Mac Roman font."""
    (ftype, first, last, widmax, kmax, _, _, fh, owloc, asc, desc, lead,
     rw) = struct.unpack_from('>HHHHhhhhHhhhH', f, 0)
    n = last - first + 3
    rb = rw * 2
    img = 26
    loc = struct.unpack_from('>%dH' % n, f, img + rb * fh)
    ow = struct.unpack_from('>%dH' % n, f, 16 + owloc * 2)
    out = {}
    for code in CODES:
        mr = macroman(code)
        i = (mr if mr is not None else -1) - first
        if not 0 <= i <= last - first or ow[i] == 0xffff:
            i = last - first + 1                       # the missing glyph
        x0, x1 = loc[i], loc[i + 1]
        dx = (ow[i] >> 8) + kmax
        rows = []
        for y in range(fh):
            v = 0
            for x in range(x0, x1):
                if f[img + y * rb + (x >> 3)] >> (7 - (x & 7)) & 1:
                    px = dx + x - x0
                    if not 0 <= px < 6:
                        if code < 0x80:
                            sys.exit('glyph %r is wider than 6 pixels' % chr(code))
                        continue            # clip accented letters
                    v |= 0x80 >> px
            rows.append(v)
        out[code] = rows
    return fh, cell or fh + max(lead, 0), out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('source')
    ap.add_argument('output', nargs='?')
    ap.add_argument('--id', type=int, default=MONACO9)
    ap.add_argument('--cell', type=int)
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    found = fonts(open(a.source, 'rb').read())
    if a.list or not a.output:
        for rid in sorted(found):
            name, f = found[rid]
            info = ''
            if len(f) >= 26:
                _, _, _, wm, _, _, _, fh = struct.unpack_from('>HHHHhhhh', f, 0)
                info = 'widMax %d height %d' % (wm, fh) if fh else ''
            print('FONT %5d  family %3d size %2d  %s %s' %
                  (rid, rid >> 7, rid & 127, name, info))
        return
    if a.id not in found:
        sys.exit('FONT %d not found in %s (try --list)' % (a.id, a.source.rsplit('/', 1)[-1]))
    fh, cell, g = glyphs(found[a.id][1], a.cell)
    if cell * 24 > 342 or cell < fh:
        sys.exit('a %d-line cell does not fit 24 rows (font is %d high)' % (cell, fh))
    out = ['*\tGenerated by tools/mkmacfont.py from FONT %d of %s' % (a.id, a.source.rsplit('/', 1)[-1]),
           '*\tApple font data: for your own use, not for redistribution',
           '\t.data', '\t.globl\t_font,_fonth,_cellh',
           '_fonth:\t.dc.w\t%d' % fh, '_cellh:\t.dc.w\t%d' % cell, '_font:']
    for code in CODES[:0x5f] + [0x7f] + CODES[0x5f:]:
        rows = g[code] if code != 0x7f else [0xfc] * fh  # DEL: solid block
        out.append('\t.dc.b\t' + ','.join('$%02x' % r for r in rows) +
                   '\t* %s' % ('DEL' if code == 0x7f else '$%02x' % code))
    out.append('\t.end')
    open(a.output, 'w').write('\n'.join(out) + '\n')
    print('%s: FONT %d, %d rows in a %d-line cell' % (a.output, a.id, fh, cell))


main()
