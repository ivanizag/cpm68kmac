#!/usr/bin/env python3
"""Try the programs of the Lisa's software disk in izlisa.

    tests/lisasoft.py --izlisa PATH/TO/headless [--no-build] [--jobs N]
                      [--make] [CASE...]

Makes cpm68klisa_software.image with ./dmake lisasoft (unless --no-build),
then, for each case below, starts the Lisa from it, a ProFile, with no
diskette, runs the case's script (as tests/lisa.py does), reads the screen
back as text (tests/screen.py) and looks for what the program should have
written.  The programs are those of the Mac's software disk
(tests/softhd.py), in the same drives, C: to H:.  The cases run in parallel,
each on its own copy of the disk, in build/lisasoftrun/NAME, with the screen
it ended on.  CASE names choose some of them.

--make also rebuilds CP/M with SUBMIT MAKE in user area 10 of C: (some
minutes) and compares the CPM.SYS it makes with build/lisa/CPM.SYS.

The exit status is 0 when everything passed.  The boot ROM is found as
tests/lisa.py finds it.
"""
import argparse, concurrent.futures, os, shutil, subprocess, sys

import lisa
import screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOFT = os.path.join(ROOT, 'cpm68klisa_software.image')

W = ' 300'              # five seconds
# name: (script, text the screen should have)
CASES = {
    'drives': ('type=dir_readme.txt| 300',
               ['C: ProFile, 1704K, SYSTEM', 'H: ProFile, 2000K, GAMES',
                'C>dir', 'C: README   TXT']),
    'hello80': ('type=com_hello|' + W * 2, ['Hello from the 8080']),
    'me': ('type=d:| 100 type=me_readme.txt|' + W * 2 + ' key=Apple+X 60 key=Apple+C' + W,
           ['-- MicroEMACS -- readme.txt -- File: readme.txt']),
    'hello': ('type=e:| 100 type=submit_c_hello|' + W * 20 + ' type=hello|' + W * 2,
              ['Hello from Alcyon C on the Lisa 2', '5 squared is 25']),
    'c': ('type=e:| 100 type=submit_c_sieve|' + W * 12 + ' type=sieve|' + W * 30,
          ['primes']),
    'ehbasic': ('type=e:| 100 type=user_5| 100 type=ehbasic|' + W * 2 +
                ' type=PRINT_6*7| 100', ['Ready', ' 42']),
    'mbasic': ('type=f:| 100 type=mbasic|' + W * 2 + ' type=PRINT_6*7| 100', [' 42']),
    'wordstar': ('type=g:| 100 type=ws|' + W * 4 + ' type=dt.txt|' + W * 4 +
                 ' type=Hello_from_WordStar| 60 key=Apple+K 30 type=d' + W * 4 +
                 ' type=x' + W * 4 + ' type=type_t.txt| 100',
                 ['G>type t.txt', 'Hello from WordStar']),
    'dbase': ('type=g:| 100 type=dbase|' + W * 4 + ' type=|' + W * 2 + ' type=?_6*7| 100',
              [' 42']),
    'zork1': ('type=h:| 100 type=zork1|' + W * 4, ['West of House']),
    'basicgames': ('type=h:| 100 type=user_1| 100 type=mbasic_bagels|' + W * 4, ['BAGELS']),
}
MAKE = 'type=user_10| 100 type=submit_make|'


def run(name, script, frames, binary, romfile, out):
    work = os.path.join(out, name)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    shutil.copy(SOFT, os.path.join(work, 'p.image'))
    png = os.path.join(work, 'screen.png')
    r = subprocess.run([binary, '-rom', romfile, '-ram', '1024', '-pram', '',
                        '-profile', 'p.image', '-frames', str(frames),
                        '-script', script, '-png', png],
                       cwd=work, capture_output=True, text=True)
    open(os.path.join(work, 'izlisa.log'), 'w').write(r.stdout + r.stderr)
    return screen.text(png) if os.path.exists(png) else []


def makecheck(disk):
    """the CPM.SYS SUBMIT MAKE left in C: user 10, against the build's: the
    partition is read with cpmtools, in the build container"""
    r = subprocess.run(['docker', 'run', '--rm', '-u', '%d:%d' % (os.getuid(), os.getgid()),
                        '-v', ROOT + ':/work', '-w', '/work', 'cpm68mac-tools', 'python3', '-c',
                        'import sys; sys.path.insert(0, "tools"); import mklisa; '
                        'a = mklisa.profile_copyout(%r, 0, 10, "CPM.SYS"); '
                        'print(a == open("build/lisa/CPM.SYS", "rb").read())'
                        % os.path.relpath(disk, ROOT)], capture_output=True, text=True)
    return r.stdout.strip() == 'True'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--izlisa', default=os.environ.get('IZLISA_HEADLESS'))
    ap.add_argument('--no-build', action='store_true')
    ap.add_argument('--jobs', type=int, default=os.cpu_count() or 4)
    ap.add_argument('--make', action='store_true',
                    help='rebuild CP/M on C: too, and compare CPM.SYS')
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'lisasoftrun'))
    ap.add_argument('cases', nargs='*', help='the cases to run (default: all)')
    a = ap.parse_args()
    if not a.izlisa:
        ap.error('give --izlisa (or IZLISA_HEADLESS)')
    for c in a.cases:
        if c not in CASES:
            ap.error('no case %s: %s' % (c, ' '.join(CASES)))
    if not a.no_build:
        subprocess.run([os.path.join(ROOT, 'dmake'), 'lisasoft'], check=True,
                       stdout=subprocess.DEVNULL)
    binary = os.path.abspath(a.izlisa)
    romfile = lisa.rom(binary)

    cases = {n: CASES[n] for n in (a.cases or CASES)}
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        jobs = {n: pool.submit(run, n, s, 3000, binary, romfile, a.out)
                for n, (s, _) in cases.items()}
        if a.make:
            jobs['make'] = pool.submit(run, 'make', MAKE + ' 30000', 3000,
                                       binary, romfile, a.out)
        for n, job in jobs.items():
            lines = job.result()
            if n == 'make':
                ok = makecheck(os.path.join(a.out, 'make', 'p.image'))
                missing = [] if ok else ['a CPM.SYS the same as build/lisa/CPM.SYS']
            else:
                text = '\n'.join(lines)
                missing = [t for t in cases[n][1] if t not in text]
            if missing:
                failed += 1
                print('FAIL %s: no %s on the screen:' % (n, ', '.join(repr(m) for m in missing)))
                print('\n'.join('     | ' + l for l in lines if l))
            else:
                print('PASS', n)
    print('%d passed, %d failed' % (len(jobs) - failed, failed))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
