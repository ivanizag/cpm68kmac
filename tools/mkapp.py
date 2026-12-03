#!/usr/bin/env python3
"""Make the CP/M Disk Maker Macintosh application, as a MacBinary file.

    mkapp.py MAKER.O CPM68K.DSK OUT.BIN

MAKER.O is the AS68 object of src/maker/maker.s.  Its code becomes the
application's CODE 1 resource, with the CODE 0 jump table the Segment Loader
starts it from, in the resource fork.  CPM68K.DSK, the boot disk, is its data
fork, which the application reads and writes to a floppy.  The file is type
APPL, creator CPMD, and comes out in MacBinary II, which hfsutils' hcopy -m
puts on an HFS volume with both forks.

The code is copied as it is, so it has to run wherever the Segment Loader
puts it: anything AS68 would have relocated is refused.  So is a Pascal
string whose length byte does not match it.
"""
import re, struct, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import dri

NAME = b'CP/M Disk Maker'
TYPE, CREATOR = b'APPL', b'CPMD'
BELOW_A5 = 1024          # the variables of maker.s, under the QuickDraw globals
IMGSIZE = 819200


def code_of(path):
    obj = dri.parse(path)
    if obj['dsize'] or obj['bsize']:
        raise SystemExit('maker: data and bss must be empty, all is in .text')
    raw = obj['raw']
    rel = obj['hdr'] + obj['tsize'] + obj['ssize']
    words = struct.unpack_from('>%dH' % (obj['tsize'] // 2), raw, rel)
    # 0 absolute, 1-3 data, text, bss, 4 external, 5 a long whose next word
    # says which, 7 an instruction
    for i, w in enumerate(words):
        if w & 7 in (1, 2, 3, 4):
            raise SystemExit('maker: offset %#x would be relocated' % (i * 2))
    return obj['text']


def check_strings(source):
    for n, line in enumerate(open(source, encoding='latin-1'), 1):
        m = re.search(r"\.dc\.b\s+(\d+),'(.*)'", line)
        if m and int(m.group(1)) != len(m.group(2)):
            raise SystemExit('%s:%d: length %s, the string has %d'
                             % (source, n, m.group(1), len(m.group(2))))


def resource_fork(resources):
    """resources: {(type, id): bytes}.  The standard resource file layout."""
    data = b''
    offsets = {}
    for key in sorted(resources):
        offsets[key] = len(data)
        data += struct.pack('>I', len(resources[key])) + resources[key]
    types = sorted({t for t, _ in resources})
    typelist = struct.pack('>H', len(types) - 1)
    refs = b''
    reflist_start = 2 + 8 * len(types)
    for t in types:
        ids = sorted(i for tt, i in resources if tt == t)
        typelist += t + struct.pack('>HH', len(ids) - 1, reflist_start + len(refs))
        for i in ids:
            refs += struct.pack('>hhI', i, -1, offsets[(t, i)]) + b'\0' * 4
    typelist_off = 28
    rmap = (b'\0' * 16 + b'\0' * 4 + b'\0' * 2 + struct.pack('>H', 0)
            + struct.pack('>HH', typelist_off, typelist_off + len(typelist) + len(refs))
            + typelist + refs)
    data_off = 256
    map_off = data_off + len(data)
    header = struct.pack('>IIII', data_off, map_off, len(data), len(rmap))
    rmap = header + rmap[16:]
    return header + b'\0' * (data_off - 16) + data + rmap


def crc16(data):
    """CRC-16/XMODEM, as MacBinary II wants"""
    crc = 0
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xffff
    return crc


def macbinary(name, ftype, creator, dfork, rfork):
    h = bytearray(128)
    h[1] = len(name)
    h[2:2 + len(name)] = name
    h[65:69] = ftype
    h[69:73] = creator
    struct.pack_into('>II', h, 83, len(dfork), len(rfork))
    h[122] = h[123] = 129      # MacBinary II, readable by version II
    struct.pack_into('>H', h, 124, crc16(h[:124]))

    def pad(b):
        return b + b'\0' * (-len(b) % 128)
    return bytes(h) + pad(dfork) + pad(rfork)


def main():
    obj, dsk, out = sys.argv[1:4]
    check_strings(__file__.rsplit('/', 2)[0] + '/src/maker/maker.s')
    code = code_of(obj)
    image = open(dsk, 'rb').read()
    if len(image) != IMGSIZE:
        raise SystemExit('%s: %d bytes, an 800K disk has %d' % (dsk, len(image), IMGSIZE))
    # CODE 0: above A5 the 32 bytes of application parameters and an
    # 8-byte jump table; below it our variables.  The one entry loads CODE 1
    # and jumps to offset 0 in it.
    code0 = struct.pack('>IIII', 32 + 8, BELOW_A5, 8, 32)
    code0 += struct.pack('>HHHH', 0, 0x3f3c, 1, 0xa9f0)   # MOVE.W #1,-(SP); _LoadSeg
    code1 = struct.pack('>HH', 0, 1) + code               # first entry 0, one entry
    rfork = resource_fork({(b'CODE', 0): code0, (b'CODE', 1): code1})
    open(out, 'wb').write(macbinary(NAME, TYPE, CREATOR, image, rfork))
    print('%s: %d bytes of code, the image in the data fork' % (out, len(code)))


main()
