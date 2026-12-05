#!/usr/bin/env python3
"""Tools for DRI CP/M-68K object/executable files (header 0x601A / 0x601B).

  dri.py info FILE          print header
  dri.py bin FILE OUT       write text+data as a flat binary (bss not included)
  dri.py base FILE TOP      print, in hex, the highest address on a 256-byte
                            boundary where FILE, bss included, ends by TOP
"""
import struct, sys

def parse(path):
    d = open(path, 'rb').read()
    magic, tsize, dsize, bsize, ssize, _res, entry = struct.unpack('>HIIIIII', d[:26])
    if magic == 0x601A:
        hdr, dstart = 28, None
    elif magic == 0x601B:            # separate data/bss base addresses
        hdr = 36
        dstart, bstart = struct.unpack('>II', d[28:36])
    else:
        raise SystemExit(f'{path}: not a DRI object (magic {magic:#x})')
    text = d[hdr:hdr + tsize]
    data = d[hdr + tsize:hdr + tsize + dsize]
    return dict(magic=magic, tsize=tsize, dsize=dsize, bsize=bsize, ssize=ssize,
                entry=entry, text=text, data=data, raw=d, hdr=hdr)

def main():
    cmd, path = sys.argv[1], sys.argv[2]
    o = parse(path)
    if cmd == 'info':
        print(f"magic={o['magic']:#x} text={o['tsize']:#x} data={o['dsize']:#x} "
              f"bss={o['bsize']:#x} syms={o['ssize']:#x} entry={o['entry']:#x}")
    elif cmd == 'bin':
        open(sys.argv[3], 'wb').write(o['text'] + o['data'])
    elif cmd == 'base':
        top = int(sys.argv[3], 16)
        print(f"{(top - o['tsize'] - o['dsize'] - o['bsize']) & ~0xff:X}")
    else:
        raise SystemExit(__doc__)

if __name__ == '__main__':
    main()
