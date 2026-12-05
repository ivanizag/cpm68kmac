#!/usr/bin/env python3
"""Build the boot tracks of a CP/M-68K Mac diskette.

  mkdisk.py BOOT.O CPM.SYS OUT.BIN [TRACKS]

BOOT.O is the AS68 object of src/boot/boot.s (position independent, linked
nowhere).  CPM.SYS is the RELOC'd system.  OUT.BIN is the reserved tracks,
TRACKS of 8K (8 by default, 64K; 5 on a 400K disk): the 1K boot blocks with sysbase/syslen patched, then CPM.SYS laid
out flat (text and data; the boot code clears the bss).
"""
import struct, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import dri

BOOTTRACKS = (int(sys.argv[4]) if len(sys.argv) > 4 else 8) * 8192
SYSBASE_OFF = 0x96          # sysbase, syslen, bssadr, bsslen in boot.s

boot = dri.parse(sys.argv[1])
cpm = dri.parse(sys.argv[2])
bb = bytearray(boot['text'] + boot['data'])
if len(bb) > 1024:
    raise SystemExit(f'boot blocks too big: {len(bb)} bytes')
bb += bytes(1024 - len(bb))

image = cpm['text'] + cpm['data']
syslen = (len(image) + 511) & ~511
image += bytes(syslen - len(image))
if 1024 + syslen > BOOTTRACKS:
    raise SystemExit(f'CP/M too big for the boot tracks: {syslen} bytes')
base = cpm['entry']
bss = base + cpm['tsize'] + cpm['dsize']
struct.pack_into('>IIII', bb, SYSBASE_OFF, base, syslen, bss, (cpm['bsize'] + 3) // 4)

out = bytes(bb) + image
out += bytes(BOOTTRACKS - len(out))
open(sys.argv[3], 'wb').write(out)
end = base + len(cpm['text']) + len(cpm['data']) + cpm['bsize']
print(f'CP/M at {base:#x}..{end:#x} (text {cpm["tsize"]:#x} data {cpm["dsize"]:#x} '
      f'bss {cpm["bsize"]:#x}), {syslen} bytes on disk')
