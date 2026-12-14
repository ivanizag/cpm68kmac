#!/usr/bin/env python3
"""Check that CP/M Disk Maker writes the boot disk, in izmac.

    tests/maker.py --izmac PATH/TO/headless [--rom PATH/TO/macplus.rom]

Builds build/maker/TEST.HDA with ./dmake (unless --no-build): the hard disk
of make hddiskmaker, with CP/M Disk Maker in place of the Finder so that the Mac
starts it.  Boots it, puts a blank 800K floppy in the internal drive, presses
Return, and waits: the program formats the floppy, writes the CP/M image,
reads it back and ejects it.  Then the floppy has to be byte for byte
cpm68kmac.dsk.

Needs izmac's headless frontend with the -insert option.  The run leaves its
files in build/makerrun: the floppy (floppy.dsk) and the screen at the end
(screen.png).  The exit status is 0 when the floppy is right.  The ROM as for
tests/run.py.
"""
import argparse, os, shutil, subprocess, sys

import macrom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--izmac', default=os.environ.get('IZMAC_HEADLESS'),
                    help='the izmac headless binary')
    ap.add_argument('--rom', default=os.environ.get('MACPLUS_ROM'),
                    help='the Macintosh Plus ROM (default: the cached copy, '
                    'downloaded the first time: see tests/macrom.py)')
    ap.add_argument('--no-build', action='store_true',
                    help='use build/maker/TEST.HDA as it is')
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'makerrun'),
                    help='where to leave the files of the run')
    a = ap.parse_args()
    if not a.izmac:
        ap.error('give --izmac (or IZMAC_HEADLESS)')
    a.rom = macrom.rom(a.rom)

    if not a.no_build:
        subprocess.run([os.path.join(ROOT, 'dmake'), 'all', 'build/maker/TEST.HDA'],
                       check=True, stdout=subprocess.DEVNULL)

    shutil.rmtree(a.out, ignore_errors=True)
    os.makedirs(a.out)
    hd = os.path.join(a.out, 'test.hda')
    floppy = os.path.join(a.out, 'floppy.dsk')
    screen = os.path.join(a.out, 'screen.png')
    shutil.copy(os.path.join(ROOT, 'build', 'maker', 'TEST.HDA'), hd)
    with open(floppy, 'wb') as f:
        f.truncate(819200)

    # The Mac takes about 40 seconds to start the program from the hard
    # disk; then the disk goes in, and Return two seconds later
    cmd = [os.path.abspath(a.izmac), '-rom', a.rom, '-hd', hd,
           '-speed', 'full', '-frames', '2400', '-insert', floppy,
           '-type', r'\w\r', '-typeframes', '12000', '-png', screen]
    run = subprocess.run(cmd, capture_output=True, text=True)
    open(os.path.join(a.out, 'izmac.log'), 'w').write(run.stdout + run.stderr)
    if run.returncode != 0:
        print('FAIL izmac: see %s/izmac.log' % a.out)
        sys.exit(1)

    same = open(floppy, 'rb').read() == open(os.path.join(ROOT, 'cpm68kmac.dsk'), 'rb').read()
    print('%s the floppy CP/M Disk Maker wrote %s cpm68kmac.dsk'
          % ('PASS' if same else 'FAIL', 'is' if same else 'is not'))
    print('OK' if same else 'FAILED: see %s (floppy.dsk, screen.png)' % a.out)
    sys.exit(0 if same else 1)


main()
