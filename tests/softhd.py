#!/usr/bin/env python3
"""Try the programs of the software disk in izmac.

    tests/softhd.py --izmac PATH/TO/headless [--rom PATH/TO/macplus.rom]
                    [--no-build] [--jobs N] [--make] [CASE...]

Makes cpm68kmac_software.hda with ./dmake (unless --no-build), then, for
each case below, starts the Mac from the software disk, with no floppy (the
disk is bootable: src/hdboot), types the case's keys, reads the screen back
as text (tests/screen.py) and looks for what the program should have
written.  The cases run in
parallel, each on its own copy of the disks, in build/softrun/NAME, with the
screen it ended on.  CASE names choose some of them.

--make also rebuilds CP/M with SUBMIT MAKE in user area 10 of C: (about
five minutes) and compares the CPM.SYS it makes with build/sys/CPM.SYS.

The exit status is 0 when everything passed.  The ROM and izmac are found
as tests/run.py finds them.
"""
import argparse, concurrent.futures, os, shutil, subprocess, sys

import macrom
import screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

W = r'\w\w\w\w\w'       # ten seconds
# name: (keys, frames to run after typing, text the screen should have)
CASES = {
    'drives': (r'dir readme.txt\r', 3000, ['C: SCSI 0:1, 16M, SYSTEM',
                                            'H: SCSI 0:6, 16M, GAMES',
                                            'C>dir', 'C: README   TXT']),
    'eject': (r'c:\rdir eject.68k\r', 3000, ['C: EJECT    68K']),
    'hello80': (r'c:\rcom hello\r' + W, 3000, ['Hello from the 8080']),
    'em': (r'd:\rem readme.txt\r' + W, 3000, ['uEMACS 3.61', 'MicroEMACS 3.6 for']),
    'hello': (r'e:\rsubmit c hello\r' + W * 6 + r'hello\r' + W, 3000,
              ['Hello from Alcyon C on the Macintosh Plus', '5 squared is 25']),
    'c': (r'e:\rsubmit c sieve\r' + W * 6 + r'sieve\r' + W * 3, 3000,
          ['primes']),
    'cbasic': (r'e:\ruser 1\rsubmit cb hello\r' + W * 4 + r'hello\r' + W, 3000,
               ['LINK68']),
    'pascalmt': (r'e:\ruser 2\rsubmit mt test1\r' + W * 5, 3000, ['LINK68']),
    'svspascal': (r'e:\ruser 4\rsubmit p example\r' + W * 6 + r'example\r' + W, 4000,
                  ['I got called']),
    'ehbasic': (r'e:\ruser 5\rehbasic\r' + W + r'PRINT 6*7\r\w', 3000, ['Ready', ' 42']),
    'mbasic': (r'f:\rmbasic\r' + W + r'PRINT 6*7\r\w', 3000, [' 42']),
    'algolm': (r'f:\ruser 1\ralgolm hanoi\r' + W * 2 + r'runalg hanoi\r' + W + r'3\r' + W,
               3000, ['1   ->     3']),
    'c80': (r'f:\ruser 2\rc hello\r' + W * 3, 9000, ['0 errors in compilation']),
    'mulisp': (r'f:\ruser 3\rmulisp\r' + W + r'(PLUS 2 3)\r\w', 3000, ['muLISP-80', '5']),
    'wordstar': (r'g:\rws\r' + W * 2 + r'dt.txt\r' + W * 2 + r'Hello from WordStar\r\w^kd' +
                 W * 2 + r'x' + W * 2 + r'type t.txt\r\w', 3000, ['G>type t.txt',
                                                                 'Hello from WordStar']),
    'dbase': (r'g:\rdbase\r' + W * 2 + r'\r' + W + r'? 6*7\r\w', 3000, [' 42']),
    'zork1': (r'h:\rzork1\r' + W * 2, 3000, ['West of House']),
    'enchanter': (r'h:\renchante\r' + W * 3, 3000, ['Score: 0/0', 'warlock Krill']),
    'adventure': (r'h:\radventur\r' + W + r'123\r' + W + r'no\r' + W, 3000,
                  ['end of a road']),
    'wumpus': (r'h:\rwumpus\r' + W, 3000, ['WUMPUS', 'INSTRUCTIONS']),
    'basicgames': (r'h:\ruser 1\rmbasic bagels\r' + W * 2, 3000, ['BAGELS']),
    'othello': (r'h:\ruser 2\rothello\r' + W * 2, 3000, ['"OTHELLO"']),
}


def run(name, keys, frames, izmac, rom, out):
    work = os.path.join(out, name)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    shutil.copy(os.path.join(ROOT, 'cpm68kmac_software.hda'), os.path.join(work, 'h.hda'))
    png = os.path.join(work, 'screen.png')
    r = subprocess.run([izmac, '-rom', rom, '-hd', 'h.hda',
                        '-speed', 'full', '-frames', '1500', '-type', keys,
                        '-typeframes', str(frames), '-png', png],
                       cwd=work, capture_output=True, text=True)
    open(os.path.join(work, 'izmac.log'), 'w').write(r.stdout + r.stderr)
    return screen.text(png) if os.path.exists(png) else []


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--izmac', default=os.environ.get('IZMAC_HEADLESS'))
    ap.add_argument('--rom', default=os.environ.get('MACPLUS_ROM'))
    ap.add_argument('--no-build', action='store_true')
    ap.add_argument('--jobs', type=int, default=os.cpu_count() or 4)
    ap.add_argument('--make', action='store_true',
                    help='rebuild CP/M on C: too, and compare CPM.SYS')
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'softrun'))
    ap.add_argument('cases', nargs='*', help='the cases to run (default: all)')
    a = ap.parse_args()
    if not a.izmac:
        ap.error('give --izmac (or IZMAC_HEADLESS)')
    izmac, rom = os.path.abspath(a.izmac), macrom.rom(a.rom)
    for c in a.cases:
        if c not in CASES:
            ap.error('no case %s: %s' % (c, ' '.join(CASES)))
    if not a.no_build:
        subprocess.run([os.path.join(ROOT, 'dmake'), 'softhd'], check=True,
                       stdout=subprocess.DEVNULL)

    cases = {n: CASES[n] for n in (a.cases or CASES)}
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        jobs = {n: pool.submit(run, n, k, f, izmac, rom, a.out) for n, (k, f, _) in cases.items()}
        if a.make:
            jobs['make'] = pool.submit(run, 'make', r'c:\ruser 10\rsubmit make\r', 40000,
                                       izmac, rom, a.out)
        for n, job in jobs.items():
            lines = job.result()
            text = '\n'.join(lines)
            if n == 'make':
                ok = makecheck(os.path.join(a.out, 'make', 'h.hda'))
                missing = [] if ok else ['a CPM.SYS the same as build/sys/CPM.SYS']
            else:
                missing = [t for t in cases[n][2] if t not in text]
            if missing:
                failed += 1
                print('FAIL %s: no %s on the screen:' % (n, ', '.join(repr(m) for m in missing)))
                print('\n'.join('     | ' + l for l in lines if l))
            else:
                print('PASS', n)
    print('%d passed, %d failed' % (len(jobs) - failed, failed))
    sys.exit(1 if failed else 0)


def makecheck(hda):
    """the CPM.SYS SUBMIT MAKE left in C: user 10, against the build's: the
    partition is read with cpmtools, in the build container"""
    r = subprocess.run(['docker', 'run', '--rm', '-u', '%d:%d' % (os.getuid(), os.getgid()),
                        '-v', ROOT + ':/work', '-w', '/work', 'cpm68mac-tools', 'python3', '-c',
                        'import sys; sys.path.insert(0, "tools"); import cpmhd; '
                        'a = cpmhd.copyout(%r, 0, 10, "CPM.SYS"); '
                        'print(a == open("build/sys/CPM.SYS", "rb").read())'
                        % os.path.relpath(hda, ROOT)], capture_output=True, text=True)
    return r.stdout.strip() == 'True'


if __name__ == '__main__':
    main()
