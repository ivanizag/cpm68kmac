#!/usr/bin/env python3
"""Try CP/M-68K for the Lisa 2 in izlisa.

    tests/lisa.py --izlisa PATH/TO/headless [--no-build] [--jobs N] [CASE...]

Makes cpm68klisa_floppy.dc42 and cpm68klisa_profile.image with ./dmake
lisa (unless --no-build), then, for each case below, starts izlisa's headless frontend
with a copy of the diskette in the drive, of the ProFile on the parallel
port, or both.  The parameter memory is blank, and then the boot ROM starts
the ProFile if there is one and the diskette if not; or it names the Sony,
so that the ROM starts the diskette with a ProFile there too; or it is all
zeros, which names device 0, the ProFile of a Lisa 2, as 0 in BOOTDVCE.
It runs the case's script (izlisa's -script steps:
type= with _ for a space and | for Return, key=Apple+Z for Control-Z, and
frame counts), reads the screen back as text (tests/screen.py) and looks for
what should be there.  A case with a second script starts the Lisa again
from the same disks, as izlisa wrote them back, and runs that: to see that
what the first run wrote is still there.  The cases run in parallel, each in
build/lisarun/NAME, with the screen it ended on.  CASE names choose some of
them.

The boot ROM, revision H, is Apple's and not part of this project: izlisa
downloads it from Bitsavers the first time, into
$XDG_CACHE_HOME/cpm68mac/lisa (by default ~/.cache/cpm68mac/lisa), and checks
it.  The exit status is 0 when everything passed.
"""
import argparse, concurrent.futures, os, shutil, struct, subprocess, sys

import screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISK = os.path.join(ROOT, 'cpm68klisa_floppy.dc42')
PROFILE = os.path.join(ROOT, 'cpm68klisa_profile.image')
ROMNAME = 'lisa_boot_rom_h.bin'

BANNER = 'CP/M-68K 1.3 for the Lisa 2'
PRO = 'C: ProFile, 4800K, CP/M-68K'      # its partition, listed at boot
FL = 'RW, FREE SPACE:       116K'       # the diskette, as built
PF = 'RW, FREE SPACE:     4,512K'       # the ProFile, as built
OFF = 'The Lisa is off'                 # izlisa, when it switched off


def case(script, expect, then=None, ram=1024, disks='floppy', pram='blank',
         log=()):
    """a case: its script, the text the screen should have at the end, a
    script after starting again, the memory in K, the disks (floppy,
    profile or both), the parameter memory (blank, sony or zero) and what
    izlisa should have said"""
    return dict(script=script, expect=expect, then=then, ram=ram,
                disks=disks, pram=pram, log=log)


CASES = {
    'boot': case('type=dir| 300 type=stat| 600',
                 [BANNER, 'Memory 1024K, TPA 926K', 'A: PIP      68K', 'A: ' + FL]),
    # writes: PIP copies a program, which runs; started again, it is there
    'pip': case('type=pip_x.68k=stat.68k| 900 type=x| 600',
                ['A: X        68K', 'A: RW, FREE SPACE:        88K'],
                then='type=dir_x.68k| 300 type=x| 600'),
    # the Apple key is Control: Apple-Z ends ED's insert
    'ed': case('type=ed_t.txt| 400 type=i| 100 type=Hello_from_ED| 60 '
               'key=Apple+Z 100 type=e| 400 type=dump_t.txt| 400',
               ['4865 6C6C 6F20 6672 6F6D 2045 440D']),
    # the TPA runs up to the screen, whatever the memory
    '512k': case('type=stat| 600', [BANNER, 'Memory 512K, TPA 414K', 'A: ' + FL],
                 ram=512),
    '2m': case('type=stat| 600', [BANNER, 'Memory 2048K, TPA 1950K', 'A: ' + FL],
               ram=2048),
    # no ProFile: B: (the Lisa 2 has one drive) and C: are no drives
    'nob': case('type=stat_b:| 300 type=a| 300 type=stat_c:| 300 type=a| 300',
                ['CP/M Disk select error on drive B',
                 'CP/M Disk select error on drive C']),
    # started from the ProFile: its partition is C:, and CP/M starts there
    'profile': case('type=dir| 300 type=stat| 600',
                    [BANNER, PRO, 'C>dir', 'C: DDT      68K', 'PIP      68K', 'C: ' + PF],
                    disks='profile'),
    # writes on the ProFile, there after starting again
    'propip': case('type=pip_x.68k=stat.68k| 900 type=x| 600',
                   ['C: X        68K', 'C: RW, FREE SPACE:     4,484K'],
                   then='type=dir_x.68k| 300 type=x| 600', disks='profile'),
    # from the ProFile, the diskette is A:
    'profilea': case('type=stat_a:| 600 type=dir_a:| 600',
                     [PRO, 'A: ' + FL, 'A: PIP      68K'], disks='both'),
    # from the diskette, the ProFile is C:, and written
    'floppypro': case('type=pip_c:x.68k=stat.68k| 900 type=c:x| 600',
                      [PRO, 'A: ' + FL, 'C: RW, FREE SPACE:     4,484K'],
                      then='type=dir_c:x.68k| 300 type=c:x| 600', disks='both',
                      pram='sony'),
    # the power switch: the Lisa is off, the diskette out, and what PIP
    # wrote is there when it starts again
    'off': case('type=pip_x.68k=stat.68k| 900 power 600',
                ['A: X        68K', 'A: RW, FREE SPACE:        88K'],
                then='type=dir_x.68k| 300 type=x| 600', log=[OFF]),
    'prooff': case('type=pip_x.68k=stat.68k| 900 power 600',
                   ['C: X        68K', 'C: RW, FREE SPACE:     4,484K'],
                   then='type=dir_x.68k| 300 type=x| 600', disks='profile',
                   log=[OFF]),
    # EJECT: the diskette out, a request for another, and CP/M reads the
    # one put in; from the ProFile, the diskette as A:, and C: no floppy
    'eject': case('type=eject| 300 disk=a.dc42 300 type=dir_stat.68k| 300',
                  ['Insert a CP/M disk in A:, or turn the computer off',
                   'A>dir stat.68k', 'A: STAT     68K']),
    'proeject': case('type=eject_a:| 300 type=eject| 300 type=eject_a:| 300',
                     ['C>eject a:', 'The disk in C: could not be ejected',
                      'There is no disk in A:'], disks='both'),
    # Apple-Shift-1 ejects, as the welcome says (disk= waits for the drive
    # to be empty, or stops the script); ^C reads the one put in
    'ejectkey': case('key=Apple+Shift+1 300 disk=a.dc42 300 key=Apple+C 100 '
                     'type=dir_stat.68k| 300',
                     ['Apple-Shift-1 ejects the diskette', 'A>dir stat.68k',
                      'A: STAT     68K']),
    # the same with the keypad's 1
    'ejectpad': case('key=Apple+Shift+Pad1 300 disk=a.dc42 300 key=Apple+C 100 '
                     'type=dir_stat.68k| 300',
                     ['A>dir stat.68k', 'A: STAT     68K']),
    # a parameter memory of zeros: device 0, the ProFile, 0 in BOOTDVCE
    'device0': case('type=stat| 600', [PRO, 'C: ' + PF],
                    disks='profile', pram='zero'),
}


def parameter_memory(kind):
    """izlisa's parameter memory file: the boot ROM's own 16 bytes, then
    the system's 64, read as 32 words (every other byte at $FCC181), whose
    sum, rotated left after each word, must come to 0 (the ROM's
    VFYCHKSM).  The startup device is the high nibble of $FCC189; sony
    names 1, the Sony.  zero is all zeros, a sum of 0 too."""
    if kind == 'zero':
        return bytes(80)
    pm = bytearray(64)
    pm[(0xc189 - 0xc181) // 2] = 0x10
    total = 0
    for i in range(31):
        total = (total + struct.unpack_from('>H', pm, 2 * i)[0]) & 0xffff
        total = ((total << 1) | (total >> 15)) & 0xffff
    struct.pack_into('>H', pm, 62, -total & 0xffff)
    return bytes([0xff] * 16) + bytes(pm)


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


def izlisa(binary, romfile, c, script, png, work):
    # frames to the A> prompt: the boot ROM's memory test is slow, and
    # longer the more memory there is
    boot = 2000 + c['ram']
    args = [binary, '-rom', romfile, '-ram', str(c['ram']),
            '-frames', str(boot), '-script', script, '-png', png]
    if c['pram'] == 'blank':
        args += ['-pram', '']
    else:
        # izlisa writes it back as it stops: a fresh copy each start
        path = os.path.join(work, 'pram.bin')
        open(path, 'wb').write(parameter_memory(c['pram']))
        args += ['-pram', path]
    if c['disks'] in ('profile', 'both'):
        args += ['-profile', 'p.image']
    if c['disks'] in ('floppy', 'both'):
        args += ['a.dc42']
    r = subprocess.run(args, cwd=work, capture_output=True, text=True)
    open(os.path.join(work, 'izlisa.log'), 'a').write(r.stdout + r.stderr)


def run(name, c, binary, romfile, out):
    work = os.path.join(out, name)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    shutil.copy(DISK, os.path.join(work, 'a.dc42'))
    shutil.copy(PROFILE, os.path.join(work, 'p.image'))
    png = os.path.join(work, 'screen.png')
    izlisa(binary, romfile, c, c['script'], png, work)
    if c['then'] is not None:
        izlisa(binary, romfile, c, c['then'], png, work)
    log = open(os.path.join(work, 'izlisa.log')).read()
    return (screen.text(png) if os.path.exists(png) else []), log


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
        jobs = {n: pool.submit(run, n, c, binary, romfile, a.out)
                for n, c in cases.items()}
        for n, job in jobs.items():
            lines, log = job.result()
            text = '\n'.join(lines)
            missing = [t for t in cases[n]['expect'] if t not in text]
            missing += [t for t in cases[n]['log'] if t not in log]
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
