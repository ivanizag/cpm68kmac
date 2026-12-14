#!/usr/bin/env python3
"""Make CP/M-68K partitions on SCSI hard disk images.

    cpmhd.py new DISK MB [MB...] [--boot BOOTTRK.BIN HDBOOT.O]
                                              a disk with only CP/M partitions,
                                              which the Mac can start from
                                              with --boot
    cpmhd.py add DISK MB                      a CP/M partition at the end of
                                              an Apple disk
    cpmhd.py fill DISK N [--from FLOPPY] [FILE...]
                                              copy files into the CP/M
                                              partition N (0 is the first)

The BIOS looks for partitions of type CPM68K in the Apple partition map of
every SCSI disk and makes each one a drive, C: on.  The size of a partition
sets the format, as in the BIOS (src/bios/bios.c): 4K blocks up to 16M, 8K up
to 32M, 16K up to 64M, at most 4096 of them; 1024 directory entries.  A disk
made by new has a driver descriptor map with no driver, so that the Mac does
not try to start from it, and the map itself in blocks 1 to 63.

With --boot the Mac starts CP/M from the disk, with no floppy.  The driver
descriptor map names a driver of our own, src/hdboot/hdboot.s (HDBOOT.O, as
AS68 makes it), which the disk carries in an Apple_Driver partition; the
driver makes a drive of a CPMBOOT partition that holds BOOTTRK.BIN, the boot
blocks and CPM.SYS as on the floppy's boot tracks.  At offset $60 of block 0
come 'CPMBOOT!' and the first block and size of that partition, which is how
the driver knows its disk.  A System floppy in the drive still starts first.

fill takes every file of the CP/M floppy image FLOPPY, user 0, and the FILEs,
and copies them in with cpmtools (cpmcp): run it in the build container.
"""
import argparse, os, shutil, struct, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dri

BLOCK = 512
MAP_BLOCKS = 63          # the map, in blocks 1 to 63, as HD SC Setup does
FIRST = 1 + MAP_BLOCKS
TYPE = b'CPM68K'
NAME = b'CP/M-68K'
MAXBLOCKS = 4096         # CP/M blocks of a drive at most
DIRENTRIES = 1024
TRACK = 8192             # a CP/M track, 16 blocks
DRIVER_BLOCKS = 16       # room for the boot driver
BOOT_BLOCKS = 128        # the boot area: 64K, as the floppy's boot tracks


def geometry(nblk):
    """The CP/M block size and the 512-byte blocks used of a partition of
    nblk, as the BIOS works them out (hdadd)"""
    nblk &= ~15
    sh = 3
    while sh < 5 and (nblk >> sh) > MAXBLOCKS:
        sh += 1
    nb = min(nblk >> sh, MAXBLOCKS)
    if nb < 64:
        raise SystemExit('a CP/M partition needs at least 128K')
    return BLOCK << sh, nb << sh


def entry(count, start, nblk, name, ptype, status=0x37):
    e = bytearray(BLOCK)
    e[0:2] = b'PM'
    struct.pack_into('>III', e, 4, count, start, nblk)
    e[16:16 + len(name)] = name
    e[48:48 + len(ptype)] = ptype
    struct.pack_into('>III', e, 80, 0, nblk, status)   # data start, count, status
    return e


def ddm(total):
    d = bytearray(BLOCK)
    struct.pack_into('>2sHI', d, 0, b'ER', BLOCK, total)
    return d


def driver(obj):
    """the code of the boot driver, out of its AS68 object, in whole
    blocks: it has to be position independent, as the ROM loads it
    anywhere"""
    o = dri.parse(obj)
    code = o['text'] + o['data']
    n = len(code)
    at = o['hdr'] + n + o['ssize']          # past the symbols
    rel = o['raw'][at:at + n]
    for i in range(0, len(rel), 2):
        if struct.unpack('>H', rel[i:i + 2])[0] & 7 in (1, 2, 3):
            raise SystemExit('%s: an absolute address at %#x: not position independent'
                             % (obj, i))
    if n > DRIVER_BLOCKS * BLOCK:
        raise SystemExit('%s: the driver is bigger than %d blocks' % (obj, DRIVER_BLOCKS))
    return code + bytes(-n % BLOCK)


def blocks(mb):
    n = int(mb * 2048)
    if n > MAXBLOCKS * 32:
        raise SystemExit('%s: a CP/M drive is at most 64M' % mb)
    return n


def partitions(disk):
    """The CPM68K partitions of disk: (start, blocks), in map order"""
    found = []
    with open(disk, 'rb') as f:
        f.seek(BLOCK)
        b = f.read(BLOCK)
        count = struct.unpack('>I', b[4:8])[0] if b[:2] == b'PM' else 0
        for i in range(1, count + 1):
            f.seek(i * BLOCK)
            b = f.read(BLOCK)
            if b[:2] != b'PM':
                break
            if b[48:80].split(b'\0')[0] == TYPE:
                found.append(struct.unpack('>II', b[8:16]))
    return found


def new(disk, sizes, boot=None, names=None):
    """a disk with CP/M partitions of these sizes in MB, bootable when
    boot is (BOOTTRK.BIN, HDBOOT.O).  names, if given, name the partitions
    in the map, which the BIOS shows at the cold boot; else CP/M-68K"""
    sizes = [blocks(mb) for mb in sizes]
    names = [n.encode('ascii')[:31] for n in names] if names else [NAME] * len(sizes)
    first = FIRST + (DRIVER_BLOCKS + BOOT_BLOCKS if boot else 0)
    total = first + sum(sizes)
    count = 1 + len(sizes) + (2 if boot else 0)
    d = ddm(total)
    entries = [entry(count, 1, MAP_BLOCKS, b'Apple', b'Apple_partition_map', 0x3)]
    if boot:
        code = driver(boot[1])
        area = open(boot[0], 'rb').read()
        if len(area) != BOOT_BLOCKS * BLOCK:
            raise SystemExit('%s: not the %dK of the boot tracks' % (boot[0], BOOT_BLOCKS // 2))
        bstart = FIRST + DRIVER_BLOCKS
        # one driver, for the Macintosh (ddType 1)
        # sbDevType, sbDevId, sbData, sbDrvrCount, then ddBlock, ddSize,
        # ddType of the one driver
        struct.pack_into('>HHIHIHH', d, 8, 1, 1, 0, 1, FIRST, len(code) // BLOCK, 1)
        struct.pack_into('>8sII', d, 0x60, b'CPMBOOT!', bstart, BOOT_BLOCKS)
        entries.append(entry(count, FIRST, DRIVER_BLOCKS, b'CP/M-68K boot driver',
                             b'Apple_Driver'))
        entries.append(entry(count, bstart, BOOT_BLOCKS, b'CP/M-68K boot', b'CPMBOOT'))
    start = first
    for n, name in zip(sizes, names):
        entries.append(entry(count, start, n, name, TYPE))
        start += n
    with open(disk, 'wb') as f:
        f.write(d)
        for e in entries:
            f.write(e)
        f.write(bytes(BLOCK * (MAP_BLOCKS - len(entries))))
        if boot:
            f.write(code + bytes(DRIVER_BLOCKS * BLOCK - len(code)))
            f.write(area)
        for n in sizes:
            f.write(b'\xe5' * (n * BLOCK))      # an empty directory, and more


def add(disk, mb):
    n = blocks(mb)
    with open(disk, 'r+b') as f:
        d = bytearray(f.read(BLOCK))
        if d[:2] != b'ER':
            raise SystemExit(disk + ': no driver descriptor map')
        total = struct.unpack('>I', d[4:8])[0]
        f.seek(BLOCK)
        count = struct.unpack('>I', f.read(8)[4:8])[0]
        f.seek(BLOCK)
        if f.read(BLOCK)[48:67] != b'Apple_partition_map':
            raise SystemExit(disk + ': the map does not start with its own entry')
        f.seek(BLOCK)
        mapsize = struct.unpack('>I', f.read(16)[12:16])[0]
        if count + 1 > mapsize:
            raise SystemExit(disk + ': the partition map is full')
        count += 1
        for i in range(1, count):
            f.seek(i * BLOCK + 4)
            f.write(struct.pack('>I', count))
        f.seek(count * BLOCK)
        f.write(entry(count, total, n, NAME, TYPE))
        struct.pack_into('>I', d, 4, total + n)
        f.seek(0)
        f.write(d)
        f.seek(total * BLOCK)
        f.write(b'\xe5' * (n * BLOCK))
        f.truncate((total + n) * BLOCK)


def floppyfiles(floppy, fmt='mac800'):
    """the files of user 0 of a CP/M floppy image: [(name, data)]; fmt is
    its format in tools/diskdefs, mac400 for a raw 400K image"""
    here = os.path.dirname(os.path.abspath(__file__))
    work = tempfile.mkdtemp(prefix='cpmhd')
    try:
        subprocess.run(['cpmcp', '-f', fmt, os.path.abspath(floppy), '0:*', work + '/'],
                       check=True, cwd=here)
        return [(x.upper(), open(os.path.join(work, x), 'rb').read())
                for x in sorted(os.listdir(work))]
    finally:
        shutil.rmtree(work, ignore_errors=True)


def fill(disk, n, floppy, files):
    items = [(0, os.path.basename(p).upper(), open(p, 'rb').read()) for p in files]
    if floppy:
        items += [(0, name, data) for name, data in floppyfiles(floppy)]
    copyin(disk, n, items)


def image(disk, n, work):
    """the CP/M partition n of disk as an image cpmtools reads, in work,
    with its diskdefs: the image's path, and where it is on the disk"""
    parts = partitions(disk)
    if n >= len(parts):
        raise SystemExit('%s: there is no CP/M partition %d' % (disk, n))
    return part_image(disk, parts[n], work)


def part_image(disk, part, work):
    """as image, for the partition part, (first block, blocks), of a disk
    with no partition map: the Lisa's ProFile (tools/mklisa.py)"""
    start, nblk = part
    bls, used = geometry(nblk)
    # cpmtools 2.23 crashes on a format with no system tracks: it is
    # given one, made up, in front of the partition
    open(os.path.join(work, 'diskdefs'), 'w').write(
        'diskdef cpmhd\n  seclen 128\n  tracks %d\n  sectrk 64\n'
        '  blocksize %d\n  maxdir %d\n  skew 0\n  boottrk 1\n  os 2.2\nend\n'
        % (used // 16 + 1, bls, DIRENTRIES))
    part = os.path.join(work, 'part.img')
    with open(disk, 'rb') as f:
        f.seek(start * BLOCK)
        open(part, 'wb').write(bytes(TRACK) + f.read(used * BLOCK))
    return part, start


def copyout(disk, n, user, name, part=None):
    """a file of user area user of the CP/M partition n of disk, or None;
    part as for copyin"""
    work = tempfile.mkdtemp(prefix='cpmhd')
    try:
        part, _ = part_image(disk, part, work) if part else image(disk, n, work)
        out = os.path.join(work, 'out')
        r = subprocess.run(['cpmcp', '-f', 'cpmhd', part, '%d:%s' % (user, name.lower()),
                            out], cwd=work, capture_output=True)
        return open(out, 'rb').read() if r.returncode == 0 and os.path.exists(out) else None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def copyin(disk, n, items, part=None):
    """copy files into the CP/M partition n of disk: items are (user,
    NAME.EXT, data).  With part, (first block, blocks), into that partition
    of a disk with no map, n left out"""
    work = tempfile.mkdtemp(prefix='cpmhd')
    try:
        if part:
            part, start = part_image(disk, part, work)
        else:
            part, start = image(disk, n, work)
        byuser = {}
        for user, name, data in items:
            d = os.path.join(work, 'u%d' % user)
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, name.lower())
            if os.path.exists(path):
                raise SystemExit('%s: %d:%s twice' % (disk, user, name))
            open(path, 'wb').write(data)
            byuser.setdefault(user, []).append(path)
        for user in sorted(byuser):
            subprocess.run(['cpmcp', '-f', 'cpmhd', part] + sorted(byuser[user]) +
                           ['%d:' % user], check=True, cwd=work)
        with open(disk, 'r+b') as f:
            f.seek(start * BLOCK)
            f.write(open(part, 'rb').read()[TRACK:])
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('new')
    p.add_argument('disk')
    p.add_argument('mb', nargs='+', type=float)
    p.add_argument('--boot', nargs=2, metavar=('BOOTTRK.BIN', 'HDBOOT.O'))
    p = sub.add_parser('add')
    p.add_argument('disk')
    p.add_argument('mb', type=float)
    p = sub.add_parser('fill')
    p.add_argument('disk')
    p.add_argument('n', type=int)
    p.add_argument('--from', dest='floppy')
    p.add_argument('files', nargs='*')
    a = ap.parse_args()
    if a.cmd == 'new':
        new(a.disk, a.mb, a.boot)
    elif a.cmd == 'add':
        add(a.disk, a.mb)
    else:
        fill(a.disk, a.n, a.floppy, a.files)


if __name__ == '__main__':
    main()
