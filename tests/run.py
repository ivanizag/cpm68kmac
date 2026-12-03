#!/usr/bin/env python3
"""Run the CP/M-68K test suite in izmac and report.

    tests/run.py --izmac PATH/TO/headless [--rom PATH/TO/macplus.rom]

Builds build/tests.dsk with ./dmake (unless --no-build), boots it in the
headless izmac with the modem port captured, types TESTS and waits for the
program to say TESTS FINISHED.  TESTS.68K (tests/tests.c) reports a line per
check out of the modem port; this reads them back and fails if any check
failed, if a phase did not end, or if a CHECK line, which carries bytes a
BDOS or BIOS call sent out of the port, does not have [OK] in it.

The run leaves its files in build/testrun: the disk as the run left it, what
came out of the modem port (serial.txt) and the screen at the end
(screen.png).  The exit status is 0 when everything passed.

The ROM is Apple's and is not part of this project: give it with --rom or
in the MACPLUS_ROM environment variable, or leave it out to use a cached
copy, downloaded the first time (tests/macrom.py).  Give the izmac headless
binary with --izmac or IZMAC_HEADLESS.
"""
import argparse, os, re, shutil, subprocess, sys

import macrom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHASES = ['P1', 'P2', 'P3']
READER_INPUT = b'R!'          # what tests.c expects from BIOS 7 and BDOS 3


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--izmac', default=os.environ.get('IZMAC_HEADLESS'),
                    help='the izmac headless binary')
    ap.add_argument('--rom', default=os.environ.get('MACPLUS_ROM'),
                    help='the Macintosh Plus ROM (default: the cached copy, '
                    'downloaded the first time: see tests/macrom.py)')
    ap.add_argument('--no-build', action='store_true',
                    help='use build/tests.dsk as it is')
    ap.add_argument('--frames', type=int, default=36000,
                    help='most frames to let the tests run (60 a second)')
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'testrun'),
                    help='where to leave the files of the run')
    a = ap.parse_args()
    if not a.izmac:
        ap.error('give --izmac (or IZMAC_HEADLESS)')
    a.rom = macrom.rom(a.rom)

    if not a.no_build:
        subprocess.run([os.path.join(ROOT, 'dmake'), 'testdisk'], check=True,
                       stdout=subprocess.DEVNULL)

    shutil.rmtree(a.out, ignore_errors=True)
    os.makedirs(a.out)
    disk = os.path.join(a.out, 'tests.dsk')
    serial = os.path.join(a.out, 'serial.txt')
    modemin = os.path.join(a.out, 'modemin.bin')
    screen = os.path.join(a.out, 'screen.png')
    shutil.copy(os.path.join(ROOT, 'build', 'tests.dsk'), disk)
    hd = os.path.join(a.out, 'tests.hda')
    shutil.copy(os.path.join(ROOT, 'build', 'tests.hda'), hd)
    open(modemin, 'wb').write(READER_INPUT)

    cmd = [os.path.abspath(a.izmac), '-rom', a.rom,
           '-speed', 'full', '-frames', '1200',
           '-printer', 'raw', '-printerport', 'modem', '-printerfile', serial,
           '-modemin', modemin, '-stopon', 'TESTS FINISHED',
           '-type', r'tests\r', '-typeframes', str(a.frames),
           '-png', screen, '-floppy', disk, '-hd', hd]
    run = subprocess.run(cmd, cwd=a.out, capture_output=True, text=True)
    open(os.path.join(a.out, 'izmac.log'), 'w').write(run.stdout + run.stderr)

    text = open(serial, 'rb').read().decode('latin-1') if os.path.exists(serial) else ''
    sys.exit(report(text, a.out))


def report(text, out):
    lines = [l.strip() for l in text.replace('\r', '').split('\n') if l.strip()]
    passed = [l for l in lines if l.startswith('PASS ')]
    failed = [l for l in lines if l.startswith('FAIL ')]
    checks = [l for l in lines if l.startswith('CHECK ')]
    bad_checks = [l for l in checks if '[OK]' not in l]
    ended = {m.group(1) for l in lines for m in [re.match(r'END (P\d)', l)] if m}
    missing = [p for p in PHASES if p not in ended]
    finished = 'TESTS FINISHED' in lines

    for l in lines:
        if l.startswith(('FAIL', 'CHECK', 'NOTE', 'START', 'END', '--')):
            print(l)
    for l in bad_checks:
        print('FAIL (runner) ' + l)
    print()
    print('%d passed, %d failed, %d CHECK lines (%d bad)' %
          (len(passed) + len(checks) - len(bad_checks),
           len(failed) + len(bad_checks), len(checks), len(bad_checks)))
    problems = []
    if missing:
        problems.append('phases that did not end: ' + ' '.join(missing))
    if not finished:
        problems.append('no TESTS FINISHED: the run stopped early or hung')
    if not lines:
        problems.append('nothing came out of the modem port')
    for p in problems:
        print('ERROR ' + p)
    ok = not failed and not bad_checks and not problems
    print('OK' if ok else 'FAILED: see %s (serial.txt, screen.png, izmac.log)' % out)
    return 0 if ok else 1


main()
