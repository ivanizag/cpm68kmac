#!/usr/bin/env python3
"""The CP/M-68K disks for the Lisa 2.

  mklisa.py boot LBOOT.O CPM.SYS CPM.NM OUT.BIN TRACKS
  mklisa.py dc42 IN.DSK OUT.DC42 NAME
  mklisa.py profile OUT.IMAGE BOOT.BIN BLOCKS NAME [[CPMNAME=]FILE...]

boot: the boot tracks, TRACKS of 8K.  LBOOT.O is the AS68 object of
src/lisa/lboot.s (position independent), the 512-byte block the boot ROM
loads; CPM.SYS, the RELOC'd system, follows it from the second block, text
and data (the boot block clears the bss).  sysbase, syslen, bssadr and
bsslen are patched into the boot block.  CPM.NM, the symbols of CPM.REL,
says where _cpmend is (src/lisa/lbiosa.s), a long in the data that gets
the end of the bss: the BIOS starts the TPA there.

dc42: a 400K image, as cpmtools makes it, as a Disk Copy 4.2 image with
the 12-byte tags of the Sony: those of the first block say it is a boot
block (file id $AAAA, in bytes 4-5), or the boot ROM won't start it.
The others are zero.  A Floppy Emu takes the image as it is.

profile: a ProFile of BLOCKS blocks, with one CP/M partition named NAME
in all the room after the boot area, and the FILEs in it, user 0, by the
names they have or CPMNAME.  The
boot area is BOOT.BIN, the boot block and CPM.SYS, 64K (boot, with 8
tracks).  The partitions are drives C: on (src/lisa/lbios.c); their table
is at PTABLE in the boot block: 'CPMDRVS!', the count (a word), a word 0,
then for each the first block and the blocks (longs) and a name of 16
bytes.  A partition has the format of a Mac SCSI partition of its size
(tools/cpmhd.py).  The image is a .image, the blocks whole with the
ProFile's 20-byte tags, the boot block's saying it starts the Lisa, as the
ProFile emulators of today take it (whole() below); or, named .dc42, Disk
Copy 4.2.  profile() makes one
with more partitions: tools/mksoft.py, for the Lisa's software disk.
"""
import os, struct, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import dri

PARAMS = 2                  # sysbase, syslen, bssadr, bsslen in lboot.s,
                            # after its first instruction, a short branch
BOOTID = 0xaaaa
TAG = 12
BLOCKS = 800
PROTAG = 20
PTABLE = 0x160              # the partition table in the boot block
NPART = 6                   # C: to H:
BOOTAREA = 128              # blocks: the boot block and CPM.SYS, 64K
PROFILE5 = 9728             # the blocks of a 5MB ProFile
PROFILE10 = 19456           # and of a 10MB one


def boot(bootobj, sysfile, nmfile, out, tracks):
    room = tracks * 8192
    b = dri.parse(bootobj)
    cpm = dri.parse(sysfile)
    bb = bytearray(b['text'] + b['data'])
    if len(bb) > 512:
        raise SystemExit(f'boot block too big: {len(bb)} bytes')
    bb += bytes(512 - len(bb))
    if any(bb[PTABLE:]):
        raise SystemExit(f'the boot block\'s code reaches its partition table at {PTABLE:#x}')
    if bb[0] != 0x60 or bb[1] == 0:
        raise SystemExit('the boot block does not start with a short branch')
    image = cpm['text'] + cpm['data']
    syslen = (len(image) + 511) & ~511
    image += bytes(syslen - len(image))
    if 512 + syslen > room:
        raise SystemExit(f'CP/M too big for the boot tracks: {syslen} bytes')
    size = cpm['tsize'] + cpm['dsize'] + cpm['bsize']
    base = cpm['entry']
    at = [int(f[1], 16) for f in map(str.split, open(nmfile))
          if f and f[0] == '_cpmend' and f[-1] == 'data']
    if len(at) != 1 or image[at[0]:at[0] + 4] != bytes(4):
        raise SystemExit(f'no _cpmend in the data of {nmfile}')
    image = image[:at[0]] + struct.pack('>I', base + size) + image[at[0] + 4:]
    bss = base + cpm['tsize'] + cpm['dsize']
    struct.pack_into('>IIII', bb, PARAMS, base, syslen, bss, (cpm['bsize'] + 3) // 4)
    data = bytes(bb) + image
    open(out, 'wb').write(data + bytes(room - len(data)))
    print(f'CP/M at {base:#x}..{base + size:#x} (text {cpm["tsize"]:#x} '
          f'data {cpm["dsize"]:#x} bss {cpm["bsize"]:#x}), {syslen} bytes on disk, '
          f'{room - 512 - syslen} to spare')


def checksum(data):
    s = 0
    for i in range(0, len(data), 2):
        s = (s + (data[i] << 8 | data[i + 1])) & 0xffffffff
        s = (s >> 1 | s << 31) & 0xffffffff
    return s


def dc42(raw, out, name, tag=TAG):
    data = open(raw, 'rb').read()
    if tag == TAG and len(data) != BLOCKS * 512:
        raise SystemExit(f'{raw}: not a 400K image')
    if len(data) % 512:
        raise SystemExit(f'{raw}: not a whole number of blocks')
    tags = bytearray(len(data) // 512 * tag)
    struct.pack_into('>H', tags, 4, BOOTID)
    n = name.encode('latin-1')[:63]
    hdr = bytearray(84)
    hdr[0] = len(n)
    hdr[1:1 + len(n)] = n
    # the checksum of the tags leaves out the first block's
    struct.pack_into('>IIIIBBH', hdr, 64, len(data), len(tags), checksum(data),
                     checksum(tags[tag:]), 0, 2, 0x0100)
    open(out, 'wb').write(bytes(hdr) + data + bytes(tags))


def whole(raw, out, tag):
    """raw, a plain image, as a .image: each block whole, its tag and then
    its data, from block 0 on, as the ProFile sends them, which is what
    Cameo/Aphid, ESProFile and ArcaneByte's emulator take (and izlisa).
    The first block's tag says it is a boot block; the others are zero."""
    data = open(raw, 'rb').read()
    if len(data) % 512:
        raise SystemExit(f'{raw}: not a whole number of blocks')
    with open(out, 'wb') as f:
        for i in range(0, len(data), 512):
            t = bytearray(tag)
            if i == 0:
                struct.pack_into('>H', t, 4, BOOTID)
            f.write(bytes(t) + data[i:i + 512])


def profile(out, bootbin, blocks, parts, name):
    """a ProFile image of blocks blocks: the boot area from bootbin, and
    parts, (name, blocks, items), the partitions from the end of the boot
    area on, with their files: items as for cpmhd.copyin"""
    import cpmhd
    area = bytearray(open(bootbin, 'rb').read())
    if len(area) != BOOTAREA * 512:
        raise SystemExit(f'{bootbin}: not the {BOOTAREA // 2}K of the boot area')
    if len(parts) > NPART:
        raise SystemExit(f'at most {NPART} partitions')
    t = PTABLE
    struct.pack_into('>8sHH', area, t, b'CPMDRVS!', len(parts), 0)
    start, places = BOOTAREA, []
    for pname, n, _ in parts:
        cpmhd.geometry(n)
        struct.pack_into('>II16s', area, t + 12 + 24 * len(places), start, n,
                         pname.encode('ascii')[:16])
        places.append((start, n))
        start += n
    if start > blocks:
        raise SystemExit(f'{start} blocks of partitions on a ProFile of {blocks}')
    raw = out + '.raw'
    with open(raw, 'wb') as f:
        f.write(area)
        for s, n in places:
            f.write(b'\xe5' * (n * 512))
        f.write(bytes((blocks - start) * 512))
    for (s, n), (_, _, items) in zip(places, parts):
        if items:
            cpmhd.copyin(raw, None, items, part=(s, n))
    if out.endswith('.image'):
        whole(raw, out, PROTAG)
    else:
        dc42(raw, out, name, PROTAG)
    os.remove(raw)


def profile_copyout(path, n, user, name):
    """a file of user area user of partition n of the ProFile image path
    (a .image), or None"""
    import cpmhd, tempfile
    raw = open(path, 'rb').read()
    data = b''.join(raw[i + PROTAG:i + PROTAG + 512] for i in range(0, len(raw), PROTAG + 512))
    t = PTABLE + 12 + 24 * n
    start, nblk = struct.unpack_from('>II', data, t)
    with tempfile.NamedTemporaryFile(suffix='.raw') as raw:
        raw.write(data)
        raw.flush()
        return cpmhd.copyout(raw.name, None, user, name, part=(start, nblk))


if __name__ == '__main__':
    if sys.argv[1:2] == ['boot'] and len(sys.argv) == 7:
        boot(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], int(sys.argv[6]))
    elif sys.argv[1:2] == ['dc42'] and len(sys.argv) == 5:
        dc42(sys.argv[2], sys.argv[3], sys.argv[4])
    elif sys.argv[1:2] == ['profile'] and len(sys.argv) >= 6:       # .image or .dc42
        out, bootbin, blocks, pname = sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
        items = []
        for a in sys.argv[6:]:
            n, p = a.split('=', 1) if '=' in a else (os.path.basename(a), a)
            items.append((0, n.upper(), open(p, 'rb').read()))
        profile(out, bootbin, blocks, [(pname, blocks - BOOTAREA, items)],
                'CP/M-68K ProFile')
    else:
        raise SystemExit(__doc__)
