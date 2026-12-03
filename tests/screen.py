#!/usr/bin/env python3
"""Read the CP/M screen out of an izmac screenshot.

    tests/screen.py SCREEN.PNG

Prints the 24 lines of the console as text.  It matches each 6x14 cell of
the 512x342 screen against the glyphs of src/bios/font.s, the default X11
font, so it reads only screens drawn with that font (not the Monaco build).
A cell that matches no glyph, upright or inverted (the cursor), reads as
'?'.  Used by tests/softhd.py to check what programs print.
"""
import os, re, sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS, ROWS, XOFF = 80, 24, 16


def glyphs():
    """the font: rows of 6-pixel bit patterns, tuple -> character"""
    src = open(os.path.join(ROOT, 'src', 'bios', 'font.s')).read()
    fonth = int(re.search(r'_fonth:\s*\.dc\.w\s*(\d+)', src).group(1))
    cellh = int(re.search(r'_cellh:\s*\.dc\.w\s*(\d+)', src).group(1))
    table = {}
    for line in src.split('\n'):
        m = re.match(r'\s*\.dc\.b\s+(.*?)\s*\*\s*\$([0-9a-f]+)', line)
        if not m:
            continue
        rows = tuple((int(b.strip()[1:], 16) >> 2) & 0x3f for b in m.group(1).split(','))
        rows += (0,) * (cellh - fonth)
        c = int(m.group(2), 16)
        table.setdefault(rows, chr(c))
    return table, cellh


def text(png):
    table, cellh = glyphs()
    img = Image.open(png).convert('1')
    w, h = img.size
    px = img.load()
    yoff = (h - ROWS * cellh) // 2
    black_bg = px[0, h // 2] == 0       # the border takes the background
    lines = []
    for r in range(ROWS):
        line = ''
        for c in range(COLS):
            x0, y0 = XOFF + c * 6, yoff + r * cellh
            rows = []
            for y in range(cellh):
                v = 0
                for x in range(6):
                    ink = px[x0 + x, y0 + y] != 0 if black_bg else px[x0 + x, y0 + y] == 0
                    v = (v << 1) | ink
                rows.append(v)
            rows = tuple(rows)
            ch = table.get(rows)
            if ch is None:
                ch = table.get(tuple(~v & 0x3f for v in rows), '?')
            line += ch
        lines.append(line.rstrip())
    return lines


if __name__ == '__main__':
    print('\n'.join(text(sys.argv[1])))
