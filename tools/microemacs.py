#!/usr/bin/env python3
"""Configure MicroEMACS for this CP/M-68K.

    tools/microemacs.py third_party/microemacs OUTDIR

Copies the sources of Dave Conroy's MicroEMACS for CP/M-68K (see
third_party/microemacs/README.md) to OUTDIR, for Alcyon C to compile there,
with ED.H set for this console: VT52 output, as the BIOS draws a VT52
screen of 24 lines of 80, instead of ANSI; and without the VT100 keypad,
whose ESC [ sequences the Mac keyboard does not send.

Fails, writing nothing, if ED.H is not the one these changes fit.
"""
import os, shutil, sys

SOURCES = ['BASIC.C', 'BUFFER.C', 'DISPLAY.C', 'FILE.C', 'FILEIO.C',
           'LINE.C', 'MAIN.C', 'RANDOM.C', 'REGION.C', 'SEARCH.C', 'SPAWN.C',
           'TERMIO.C', 'VT52.C', 'WINDOW.C', 'WORD.C',
           'ED.H', 'BIOS.H', 'PORTAB.H', 'STDIO.H', 'BIOS.S']

CONFIG = [
    (b'#define ANSI\t1\r\n', b'#define ANSI\t0\r\n'),
    (b'#define VT52\t0\t', b'#define VT52\t1\t'),
    (b'#define\tVT100\t1\t', b'#define\tVT100\t0\t'),
]


def main():
    if len(sys.argv) != 3:
        sys.exit('usage: microemacs.py SOURCEDIR OUTDIR')
    src, out = sys.argv[1:]
    edh = open(os.path.join(src, 'ED.H'), 'rb').read()
    for old, new in CONFIG:
        if edh.count(old) != 1:
            sys.exit('%s/ED.H is not the one these changes fit' % src)
        edh = edh.replace(old, new)
    os.makedirs(out, exist_ok=True)
    for f in SOURCES:
        if f == 'ED.H':
            open(os.path.join(out, f), 'wb').write(edh)
        else:
            shutil.copy(os.path.join(src, f), os.path.join(out, f))


main()
