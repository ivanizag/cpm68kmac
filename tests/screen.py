#!/usr/bin/env python3
"""Read the CP/M screen out of an izmac or izlisa screenshot.

    tests/screen.py SCREEN.PNG

Prints the 24 lines of the console as text.  It matches each 6x14 cell of
the 512x342 screen against the glyphs of src/bios/font.s, the default X11
font, so it reads only screens drawn with that font (not the Monaco build).
A cell that matches no glyph, upright or inverted (the cursor), reads as
'?'.  Used by tests/softhd.py to check what programs print.

A Lisa screen, 720x364, has cells 9 pixels wide: they are matched against
the font the Lisa diskette was built with, build/lisa/FONT.S, made by
tools/lisafont.py.
"""
import os, re, sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS, ROWS, XOFF = 80, 24, 16
LISA = (720, 364)


def glyphs(lisa=False):
    """the font: rows of bit patterns, 6 pixels on the Mac and 9 on the
    Lisa, tuple -> character; and the cell's height"""
    if lisa:
        src = open(os.path.join(ROOT, 'build', 'lisa', 'FONT.S')).read()
        width, bits = 9, lambda b: (int(b.strip()[1:], 16) >> 7) & 0x1ff
        pattern = r'\s*\.dc\.w\s+(.*?)\s*\*\s*\$([0-9a-f]+)'
    else:
        src = open(os.path.join(ROOT, 'src', 'bios', 'font.s')).read()
        width, bits = 6, lambda b: (int(b.strip()[1:], 16) >> 2) & 0x3f
        pattern = r'\s*\.dc\.b\s+(.*?)\s*\*\s*\$([0-9a-f]+)'
    fonth = int(re.search(r'_fonth:\s*\.dc\.w\s*(\d+)', src).group(1))
    cellh = int(re.search(r'_cellh:\s*\.dc\.w\s*(\d+)', src).group(1))
    table = {}
    for line in src.split('\n'):
        m = re.match(pattern, line)
        if not m:
            continue
        rows = tuple(bits(b) for b in m.group(1).split(','))
        rows += (0,) * (cellh - fonth)
        c = int(m.group(2), 16)
        table.setdefault(rows, chr(c))
    return table, cellh, width


def text(png):
    img = Image.open(png).convert('1')
    w, h = img.size
    px = img.load()
    lisa = (w, h) == LISA
    table, cellh, cw = glyphs(lisa)
    yoff = (h - ROWS * cellh) // 2
    if lisa:
        xoff = 0
        black_bg = px[0, 0] == 0        # the margin above the text
    else:
        xoff = XOFF
        black_bg = px[0, h // 2] == 0   # the border takes the background
    mask = (1 << cw) - 1
    lines = []
    for r in range(ROWS):
        line = ''
        for c in range(COLS):
            x0, y0 = xoff + c * cw, yoff + r * cellh
            rows = []
            for y in range(cellh):
                v = 0
                for x in range(cw):
                    ink = px[x0 + x, y0 + y] != 0 if black_bg else px[x0 + x, y0 + y] == 0
                    v = (v << 1) | ink
                rows.append(v)
            rows = tuple(rows)
            ch = table.get(rows)
            if ch is None:
                ch = table.get(tuple(~v & mask for v in rows), '?')
            line += ch
        lines.append(line.rstrip())
    return lines


if __name__ == '__main__':
    print('\n'.join(text(sys.argv[1])))
