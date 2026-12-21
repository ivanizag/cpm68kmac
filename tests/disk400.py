#!/usr/bin/env python3
"""Try the 400K disk on the Macintosh 128K, 512K and 512Ke, and starting from
the external drive, in izmac.

    tests/disk400.py --izmac PATH/TO/headless [--no-build] [--jobs N] [CASE...]

Makes cpm68kmac_400.dsk and cpm68kmac.dsk with ./dmake (unless
--no-build), then, for each case below, starts izmac as the model of the
case with a copy of the disk in the internal drive, or in the external one
with the internal one empty, as with a Floppy Emu, types the case's keys,
reads the screen back as text (tests/screen.py) and looks for what should
be there.  A case with a second
set of keys starts the Mac again from the same disk and types those: to see
that what the first run saved is still there.  The cases run in parallel,
each in build/disk400run/NAME, with the screen it ended on.  CASE names
choose some of them.

Needs izmac 1.6 or later, for -model.  The ROMs are found or downloaded as
tests/macrom.py does: the 128K's and the 512K's, and the Plus's, which the
512Ke has too.  The exit status is 0 when everything passed.
"""
import argparse, concurrent.futures, os, shutil, subprocess, sys

import macrom
import screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISK400 = os.path.join(ROOT, 'cpm68kmac_400.dsk')
DISK800 = os.path.join(ROOT, 'cpm68kmac.dsk')

W = r'\w\w\w\w\w'       # ten seconds
BANNER = 'CP/M-68K 1.3 for the Macintosh 128K and 512K'
EXTERNAL = 'Started from the external drive: it is A:, the internal one B:'
# name: (model, keys, then: keys after starting again or None,
#        text the screen should have at the end)
CASES = {
    'boot': ('128k', r'dir\r\wstat\r\w', None,
             [BANNER, 'A: PIP      68K', 'A: RW, FREE SPACE:']),
    # PIP needs tools/hitpa.py to see the memory there is on a 128K
    'pip': ('128k', r'pip x.68k=stat.68k\r' + W + r'dir x.68k\r\wx\r\w', None,
            ['A: X        68K', 'A: RW, FREE SPACE:']),
    'ed': ('128k', r'ed t.txt\r\w\wi\rHello from ED\r^z\we\r' + W + r'dump t.txt\r\w', None,
           ['4865 6C6C 6F20 6672 6F6D 2045 440D']),
    # the settings saved on the boot tracks of the 400K disk
    'setup': ('128k', r'setup\r\w\wb\ws\w\w', r'\w',
              ['Keyboard US, black background']),
    '512k': ('512k', r'dir\r\wstat\r\w', None,
             [BANNER, 'A: PIP      68K', 'A: RW, FREE SPACE:']),
    'plus': ('plus', r'dir\r\wstat\r\w', None,
             [BANNER, 'A: PIP      68K', 'A: RW, FREE SPACE:']),
    # the 800K disk needs 1MB, and says so; the 400K one starts there
    '512ke800': ('512ke', r'dir\r\w', None,
                 ['Not enough memory: CP/M-68K needs a Macintosh with 1MB.',
                  'With 512K, use the 400K disk: cpm68kmac_400.dsk']),
    '512ke': ('512ke', r'dir\r\wstat\r\w', None,
              [BANNER, 'A: PIP      68K', 'A: RW, FREE SPACE:']),
    # started from the external drive, A: is that one: SETUP saves there
    'external': ('plus', r'dir\r\wsetup\r\w\wb\ws\w\w', r'dir\r\w',
                 [EXTERNAL, 'Keyboard US, black background', 'PIP      68K']),
    'external400': ('128k', r'dir\r\wsetup\r\w\wb\ws\w\w', r'dir\r\w',
                    [EXTERNAL, 'Keyboard US, black background', 'A: PIP      68K']),
}
# the cases on the 800K disk, cpm68kmac.dsk, and those started from the
# external drive
ON800 = {'external', '512ke800'}
FROM_EXTERNAL = {'external', 'external400'}


def izmac(binary, rom, model, keys, png, work, disks):
    r = subprocess.run([binary, '-model', model, '-rom', rom, '-speed', 'full',
                        '-frames', '1500', '-type', keys, '-typeframes', '1500',
                        '-png', png] + disks,
                       cwd=work, capture_output=True, text=True)
    open(os.path.join(work, 'izmac.log'), 'a').write(r.stdout + r.stderr)


def run(name, model, keys, then, binary, out):
    work = os.path.join(out, name)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    shutil.copy(DISK800 if name in ON800 else DISK400, os.path.join(work, 'a.dsk'))
    disks = ['a.dsk']
    if name in FROM_EXTERNAL:
        # a disk with no boot blocks is put in the internal drive only once
        # the Finder runs, which it never does here: the drive stays empty
        size = os.path.getsize(os.path.join(work, 'a.dsk'))
        open(os.path.join(work, 'empty.dsk'), 'wb').truncate(size)
        disks = ['empty.dsk', 'a.dsk']
    rom = macrom.rom(model='plus' if model == '512ke' else model)
    png = os.path.join(work, 'screen.png')
    izmac(binary, rom, model, keys, png, work, disks)
    if then is not None:
        izmac(binary, rom, model, then, png, work, disks)
    return screen.text(png) if os.path.exists(png) else []


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--izmac', default=os.environ.get('IZMAC_HEADLESS'))
    ap.add_argument('--no-build', action='store_true')
    ap.add_argument('--jobs', type=int, default=os.cpu_count() or 4)
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'disk400run'))
    ap.add_argument('cases', nargs='*', help='the cases to run (default: all)')
    a = ap.parse_args()
    if not a.izmac:
        ap.error('give --izmac (or IZMAC_HEADLESS)')
    for c in a.cases:
        if c not in CASES:
            ap.error('no case %s: %s' % (c, ' '.join(CASES)))
    if not a.no_build:
        subprocess.run([os.path.join(ROOT, 'dmake'), 'cpm68kmac.dsk', 'disk400'], check=True,
                       stdout=subprocess.DEVNULL)
    binary = os.path.abspath(a.izmac)

    cases = {n: CASES[n] for n in (a.cases or CASES)}
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        jobs = {n: pool.submit(run, n, m, k, t, binary, a.out)
                for n, (m, k, t, _) in cases.items()}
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
