#!/usr/bin/env python3
"""Build CP/M-68K under CP/M-68K in izmac and compare with the host build.

    tests/selfhost.py --izmac PATH/TO/headless [--rom PATH/TO/macplus.rom]

Makes build/self-a.dsk (the boot disk with DRI's C compiler, assembler,
linker, RELOC and PIP) and build/self-b.dsk (the BIOS sources, MAKE.SUB,
the libraries), with ./dmake selfdisks unless --no-build.  Boots them in the
two drives and types B: and SUBMIT MAKE: the Mac compiles, assembles, links
and relocates CPM.SYS, and at the end PIP sends SELFHOST DONE to the punch,
the modem port, which izmac captures.  Then this takes BIOS.O, CPM.REL and
CPM.SYS off drive B (with cpmtools, in the build container) and checks that
they are byte for byte the ones the host build made.

The run leaves its files in build/selfhost.  The exit status is 0 when all
three are identical.  The ROM and izmac as for tests/run.py.
"""
import argparse, os, shutil, subprocess, sys

import macrom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DONE = 'SELFHOST DONE'
COMPARE = [('bios.o', 'BIOS.O'), ('cpm.rel', 'CPM.REL'), ('cpm.sys', 'CPM.SYS')]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--izmac', default=os.environ.get('IZMAC_HEADLESS'),
                    help='the izmac headless binary')
    ap.add_argument('--rom', default=os.environ.get('MACPLUS_ROM'),
                    help='the Macintosh Plus ROM (default: the cached copy, '
                    'downloaded the first time: see tests/macrom.py)')
    ap.add_argument('--no-build', action='store_true',
                    help='use the disks in build as they are')
    ap.add_argument('--frames', type=int, default=72000,
                    help='most frames to let the build run (60 a second)')
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'selfhost'),
                    help='where to leave the files of the run')
    a = ap.parse_args()
    if not a.izmac:
        ap.error('give --izmac (or IZMAC_HEADLESS)')
    a.rom = macrom.rom(a.rom)

    if not a.no_build:
        subprocess.run([os.path.join(ROOT, 'dmake'), 'all', 'selfdisks'],
                       check=True, stdout=subprocess.DEVNULL)

    shutil.rmtree(a.out, ignore_errors=True)
    os.makedirs(a.out)
    for d in ('self-a.dsk', 'self-b.dsk'):
        shutil.copy(os.path.join(ROOT, 'build', d), a.out)
    serial = os.path.join(a.out, 'serial.txt')

    cmd = [os.path.abspath(a.izmac), '-rom', a.rom,
           '-speed', 'full', '-frames', '1200',
           '-printer', 'raw', '-printerport', 'modem', '-printerfile', serial,
           '-stopon', DONE,
           '-type', r'b:\rsubmit make\r', '-typeframes', str(a.frames),
           '-png', os.path.join(a.out, 'screen.png'),
           '-floppy', 'self-a.dsk', '-floppy', 'self-b.dsk']
    run = subprocess.run(cmd, cwd=a.out, capture_output=True, text=True)
    open(os.path.join(a.out, 'izmac.log'), 'w').write(run.stdout + run.stderr)

    text = open(serial, 'rb').read().decode('latin-1') if os.path.exists(serial) else ''
    if DONE not in text:
        print('ERROR the build did not get to its end: see %s (screen.png)' % a.out)
        sys.exit(1)

    # Off the disk with cpmtools, which is in the build container
    uid = '%d:%d' % (os.getuid(), os.getgid())
    rel = os.path.relpath(a.out, ROOT)
    subprocess.run(['docker', 'run', '--rm', '-u', uid, '-v', ROOT + ':/work',
                    '-w', '/work/tools', 'cpm68mac-tools',
                    'cpmcp', '-f', 'mac800', '../%s/self-b.dsk' % rel] +
                   ['0:' + f for f, _ in COMPARE] + ['../' + rel + '/'],
                   check=True)

    ok = True
    for mine, host in COMPARE:
        p = os.path.join(a.out, mine)
        q = os.path.join(ROOT, 'build', 'sys', host)
        same = os.path.exists(p) and open(p, 'rb').read() == open(q, 'rb').read()
        print('%s %s built on the Mac %s the host build' %
              ('PASS' if same else 'FAIL', host,
               'is identical to' if same else 'differs from'))
        ok = ok and same
    print('OK' if ok else 'FAILED: see %s' % a.out)
    sys.exit(0 if ok else 1)


main()
