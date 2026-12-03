#!/usr/bin/env python3
"""Make CP/M-68K partitions on SCSI hard disk images.

    cpmhd.py new DISK MB [MB...]              a disk with only CP/M partitions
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

fill takes every file of the CP/M floppy image FLOPPY, user 0, and the FILEs,
and copies them in with cpmtools (cpmcp): run it in the build container.
"""
import argparse, os, shutil, struct, subprocess, sys, tempfile

BLOCK = 512
MAP_BLOCKS = 63          # the map, in blocks 1 to 63, as HD SC Setup does
FIRST = 1 + MAP_BLOCKS
TYPE = b'CPM68K'
NAME = b'CP/M-68K'
MAXBLOCKS = 4096         # CP/M blocks of a drive at most
DIRENTRIES = 1024
TRACK = 8192             # a CP/M track, 16 blocks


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


def new(disk, sizes):
    sizes = [blocks(mb) for mb in sizes]
    total = FIRST + sum(sizes)
    count = 1 + len(sizes)
    with open(disk, 'wb') as f:
        f.write(ddm(total))
        f.write(entry(count, 1, MAP_BLOCKS, b'Apple', b'Apple_partition_map', 0x3))
        start = FIRST
        for n in sizes:
            f.write(entry(count, start, n, NAME, TYPE))
            start += n
        f.write(bytes(BLOCK * (MAP_BLOCKS - 1 - len(sizes))))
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


def fill(disk, n, floppy, files):
    parts = partitions(disk)
    if n >= len(parts):
        raise SystemExit('%s: there is no CP/M partition %d' % (disk, n))
    start, nblk = parts[n]
    bls, used = geometry(nblk)
    work = tempfile.mkdtemp(prefix='cpmhd')
    try:
        here = os.path.dirname(os.path.abspath(__file__))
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
        names = [os.path.abspath(p) for p in files]
        if floppy:
            got = os.path.join(work, 'floppy')
            os.makedirs(got)
            subprocess.run(['cpmcp', '-f', 'mac800', os.path.abspath(floppy), '0:*', got + '/'],
                           check=True, cwd=here)
            names += sorted(os.path.join(got, x) for x in os.listdir(got))
        for p in names:
            subprocess.run(['cpmcp', '-f', 'cpmhd', part, p,
                            '0:' + os.path.basename(p).upper()], check=True, cwd=work)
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
        new(a.disk, a.mb)
    elif a.cmd == 'add':
        add(a.disk, a.mb)
    else:
        fill(a.disk, a.n, a.floppy, a.files)


main()
