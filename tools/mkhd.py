#!/usr/bin/env python3
"""Make a hard disk image, for a BlueSCSI or any SCSI disk emulator, that
starts a Macintosh Plus in System 6 with CP/M Disk Maker on it.

    mkhd.py [--cache DIR] [--test] MAKER.BIN OUT.HDA
    mkhd.py [--cache DIR] --fetch NAME

MAKER.BIN is the application, in MacBinary, as tools/mkapp.py makes it.  OUT
is a 20MB disk: Apple's partition map and SCSI driver, then an HFS volume,
"CP/M Maker", with:

  - the System Folder of System 6.0.8, blessed, and the boot blocks;
  - CP/M Disk Maker, which writes the CP/M boot disk to a floppy;
  - TeachText and a Read Me.

The System, the Finder and the driver are Apple's and not part of this
project.  They are downloaded once into DIR (build/cache by default) and
checked against their SHA-256: they are two images of the izmac emulator's
test suite, at a fixed commit, which izmac builds from Apple's own System
6.0.8 diskettes and HD SC Setup:

  system6.img   System 6.0.8 on a 2MB HFS volume, started once
  hddriver.img  the start of a 20MB disk formatted by HD SC Setup: its
                partition map, with an Apple_HFS partition of 40960
                blocks at block 96, and Apple's driver

--test puts CP/M Disk Maker in the System Folder in place of the Finder, so
that the Mac starts it: for the tests, which have no mouse to open it with.

--fetch only downloads NAME, one of the two images, into DIR: the build
takes Monaco 9 from system6.img for FONT=monaco.

Needs hfsutils (hformat, hmount, hcopy...): run it in the build container.
"""
import argparse, hashlib, os, shutil, subprocess, sys, tempfile, urllib.request

IZMAC = ('https://raw.githubusercontent.com/ivanizag/izmac/'
         '958399936459b8796128268604b0fce700020c7d/test_images/')
DOWNLOADS = {
    'system6.img': 'a4b677d12b6ac84e4ed42b39522cd4cf5fca9f3f8e92cba2c39f5fbb7c649542',
    'hddriver.img': 'b8157064010c304dbf278ef48870c9288ad7b78bf947bcb1b44d56c2f7ee9118',
}
HFS_START = 96           # blocks before the HFS partition: map and driver
HFS_BLOCKS = 40960       # the Apple_HFS partition of hddriver.img
VOLUME = 'CP/M Maker'
APP = 'CP/M Disk Maker'

README = """CP/M-68K for the Macintosh Plus

CP/M Disk Maker writes a CP/M-68K boot disk on an 800K floppy disk.

1. Open CP/M Disk Maker, on the CP/M Maker disk.
2. Insert a floppy disk. Everything on it will be erased.
3. Press Return. The program formats the disk, writes CP/M on it, reads it
   back to check it, and ejects it. It takes about two minutes.
4. Restart the Mac with the new disk in the internal drive: it starts CP/M.

On CP/M, ESC is the Clear key of the keypad, or Command-[. SETUP changes
the keyboard layout and the background. EJECT, or Command-Shift-1 or 2,
ejects a disk.

The CP/M on the disk is the one this hard disk was built with. To get a
newer one, build the hard disk again (make hddiskmaker).
"""


def fetch(cache, name):
    path = os.path.join(cache, name)
    want = DOWNLOADS[name]
    if os.path.exists(path) and hashlib.sha256(open(path, 'rb').read()).hexdigest() == want:
        return path
    print('download ' + IZMAC + name)
    req = urllib.request.Request(IZMAC + name, headers={'User-Agent': 'cpm68mac'})
    data = urllib.request.urlopen(req, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != want:
        raise SystemExit(name + ': the download does not have the SHA-256 expected')
    os.makedirs(cache, exist_ok=True)
    open(path + '.tmp', 'wb').write(data)
    os.replace(path + '.tmp', path)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cache', default='build/cache')
    ap.add_argument('--test', action='store_true')
    ap.add_argument('--fetch', choices=sorted(DOWNLOADS))
    ap.add_argument('app', nargs='?')
    ap.add_argument('out', nargs='?')
    a = ap.parse_args()
    if a.fetch:
        fetch(a.cache, a.fetch)
        return
    if not a.out:
        ap.error('give MAKER.BIN and OUT.HDA')

    system6 = fetch(a.cache, 'system6.img')
    driver = open(fetch(a.cache, 'hddriver.img'), 'rb').read()

    work = tempfile.mkdtemp(prefix='mkhd')
    env = dict(os.environ, HOME=work)      # hfsutils keeps its state in ~/.hcwd

    def h(*args, **kw):
        subprocess.run(list(args), check=True, env=env, cwd=work,
                       stdout=subprocess.DEVNULL, **kw)

    try:
        # The System Folder and TeachText off the System 6 volume, in
        # MacBinary, which keeps both forks and the Finder information
        sysfiles = os.path.join(work, 'sys')
        os.makedirs(sysfiles)
        h('hmount', os.path.abspath(system6))
        names = subprocess.run(['hls', '-1', ':System Folder'], check=True, env=env,
                               cwd=work, capture_output=True, text=True).stdout.split('\n')
        names = [n for n in names if n]
        for n in names:
            h('hcopy', '-m', ':System Folder:' + n, os.path.join(sysfiles, n.replace('/', '_') + '.bin'))
        h('hcopy', '-m', ':TeachText', os.path.join(work, 'TeachText.bin'))
        h('humount')

        volume = os.path.join(work, 'volume.img')
        with open(volume, 'wb') as f:
            f.truncate(HFS_BLOCKS * 512)
        h('hformat', '-l', VOLUME, volume)
        h('hmount', volume)
        h('hmkdir', ':System Folder')
        for n in names:
            src = os.path.join(sysfiles, n.replace('/', '_') + '.bin')
            if a.test and n == 'Finder':
                src = os.path.abspath(a.app)
            h('hcopy', '-m', src, ':System Folder:' + n)
        h('hattrib', '-b', ':System Folder')
        h('hcopy', '-m', os.path.abspath(a.app), ':' + APP)
        h('hcopy', '-m', os.path.join(work, 'TeachText.bin'), ':TeachText')
        readme = os.path.join(work, 'readme.txt')
        open(readme, 'w').write(README)
        h('hcopy', '-t', readme, ':Read Me')
        h('hattrib', '-t', 'TEXT', '-c', 'ttxt', ':Read Me')
        h('humount')

        # The boot blocks of the System 6 volume, which hformat leaves empty
        image = bytearray(open(volume, 'rb').read())
        image[0:1024] = open(system6, 'rb').read(1024)

        with open(a.out, 'wb') as f:
            f.write(driver[:HFS_START * 512])
            f.write(image)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print('%s: %d blocks, System 6.0.8 and %s' % (a.out, HFS_START + HFS_BLOCKS, APP))


main()
