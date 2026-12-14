#!/usr/bin/env python3
"""Try CP/M-68K for the Lisa 2 in izlisa.

    tests/lisa.py --izlisa PATH/TO/headless [--no-build] [--jobs N] [CASE...]

Makes cpm68klisa.dc42 with ./dmake lisa (unless --no-build), then, for each
case below, starts izlisa's headless frontend with a copy of the diskette
in the drive and a blank parameter memory, so that with no ProFile the boot
ROM starts the diskette.  It runs the case's script (izlisa's -script steps:
type= with _ for a space and | for Return, key=Apple+Z for Control-Z, and
frame counts), reads the screen back as text (tests/screen.py) and looks for
what should be there.  A case with a second script starts the Lisa again
from the same diskette, as izlisa wrote it back, and runs that: to see that
what the first run wrote is still there.  The cases run in parallel, each in
build/lisarun/NAME, with the screen it ended on.  CASE names choose some of
them.

The boot ROM, revision H, is Apple's and not part of this project: izlisa
downloads it from Bitsavers the first time, into
$XDG_CACHE_HOME/cpm68mac/lisa (by default ~/.cache/cpm68mac/lisa), and checks
it.  The exit status is 0 when everything passed.
"""
import argparse, concurrent.futures, os, shutil, subprocess, sys

import screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISK = os.path.join(ROOT, 'cpm68klisa.dc42')
ROMNAME = 'lisa_boot_rom_h.bin'

BANNER = 'CP/M-68K 1.3 for the Lisa 2'
# name: (memory in K, script, then: a script after starting again or None,
#        text the screen should have at the end)
CASES = {
    'boot': (1024, 'type=dir| 300 type=stat| 600', None,
             [BANNER, 'Memory 1024K, TPA 932K', 'A: PIP      68K',
              'A: RW, FREE SPACE:       118K']),
    # writes: PIP copies a program, which runs; started again, it is there
    'pip': (1024, 'type=pip_x.68k=stat.68k| 900 type=x| 600',
            'type=dir_x.68k| 300 type=x| 600',
            ['A: X        68K', 'A: RW, FREE SPACE:        90K']),
    # the Apple key is Control: Apple-Z ends ED's insert
    'ed': (1024, 'type=ed_t.txt| 400 type=i| 100 type=Hello_from_ED| 60 '
           'key=Apple+Z 100 type=e| 400 type=dump_t.txt| 400', None,
           ['4865 6C6C 6F20 6672 6F6D 2045 440D']),
    # the TPA runs up to the screen, whatever the memory
    '512k': (512, 'type=stat| 600', None,
             [BANNER, 'Memory 512K, TPA 420K', 'A: RW, FREE SPACE:']),
    '2m': (2048, 'type=stat| 600', None,
           [BANNER, 'Memory 2048K, TPA 1956K', 'A: RW, FREE SPACE:']),
}


def rom(binary):
    """the boot ROM, downloaded by izlisa into the cache the first time"""
    base = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    cache = os.path.join(base, 'cpm68mac', 'lisa')
    path = os.path.join(cache, ROMNAME)
    if not os.path.exists(path):
        os.makedirs(cache, exist_ok=True)
        print('%s: izlisa downloads it' % ROMNAME, file=sys.stderr)
        subprocess.run([binary, '-pram', '', '-frames', '1'], cwd=cache,
                       check=True, capture_output=True)
    return path


def izlisa(binary, romfile, ram, script, png, work):
    # frames to the A> prompt: the boot ROM's memory test is slow, and
    # longer the more memory there is
    boot = 2000 + ram
    r = subprocess.run([binary, '-rom', romfile, '-pram', '', '-ram', str(ram),
                        '-frames', str(boot), '-script', script, '-png', png,
                        'a.dc42'],
                       cwd=work, capture_output=True, text=True)
    open(os.path.join(work, 'izlisa.log'), 'a').write(r.stdout + r.stderr)


def run(name, ram, script, then, binary, romfile, out):
    work = os.path.join(out, name)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    shutil.copy(DISK, os.path.join(work, 'a.dc42'))
    png = os.path.join(work, 'screen.png')
    izlisa(binary, romfile, ram, script, png, work)
    if then is not None:
        izlisa(binary, romfile, ram, then, png, work)
    return screen.text(png) if os.path.exists(png) else []


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--izlisa', default=os.environ.get('IZLISA_HEADLESS'))
    ap.add_argument('--no-build', action='store_true')
    ap.add_argument('--jobs', type=int, default=os.cpu_count() or 4)
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'lisarun'))
    ap.add_argument('cases', nargs='*', help='the cases to run (default: all)')
    a = ap.parse_args()
    if not a.izlisa:
        ap.error('give --izlisa (or IZLISA_HEADLESS)')
    for c in a.cases:
        if c not in CASES:
            ap.error('no case %s: %s' % (c, ' '.join(CASES)))
    if not a.no_build:
        subprocess.run([os.path.join(ROOT, 'dmake'), 'lisa'], check=True,
                       stdout=subprocess.DEVNULL)
    binary = os.path.abspath(a.izlisa)
    romfile = rom(binary)

    cases = {n: CASES[n] for n in (a.cases or CASES)}
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        jobs = {n: pool.submit(run, n, m, s, t, binary, romfile, a.out)
                for n, (m, s, t, _) in cases.items()}
        for n, job in jobs.items():
            lines = job.result()
            text = '\n'.join(lines)
            missing = [t for t in cases[n][3] if t not in text]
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
