#!/usr/bin/env python3
"""Build the boot tracks of a CP/M-68K Mac diskette.

  mkdisk.py BOOT.O CPM.SYS FONT.O OUT.BIN [TRACKS]

BOOT.O is the AS68 object of src/boot/boot.s (position independent, linked
nowhere).  CPM.SYS is the RELOC'd system.  OUT.BIN is the reserved tracks,
TRACKS of 8K (8 by default, 64K; 5 on a 400K disk): the 1K boot blocks with
sysbase/syslen patched, then CPM.SYS laid out flat (text and data; the boot
code clears the bss).

After their code the boot blocks get the message they show when the Mac has
not enough memory, with the glyphs it uses, and no others, from FONT.O, the
console font.
"""
import struct, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import dri

OUT = sys.argv[4]
BOOTTRACKS = (int(sys.argv[5]) if len(sys.argv) > 5 else 8) * 8192
SYSBASE_OFF = 0x96          # sysbase, syslen, bssadr, bsslen in boot.s
SCREEN = 0x5900             # from the start of the screen to the end of the memory


def message(lines, font):
    """the message as boot.s draws it: four words, where its first line goes
    in the screen, the rows of a glyph, the bytes from a line to the next and
    the bytes of the glyphs; the glyphs; the text, as glyph numbers, with $FF
    at the end of a line and $FE at the end of the last"""
    fonth, cellh = struct.unpack('>HH', font[:4])
    chars = sorted(set(''.join(lines)))
    glyphs = [font[4 + (ord(c) - 32) * fonth:][:fonth] for c in chars]
    # without the rows that are blank in all of them
    used = [r for r in range(fonth) if any(g[r] for g in glyphs)]
    top, rows = used[0], used[-1] + 1 - used[0]
    bits = b''.join(g[top:top + rows] for g in glyphs)
    text = b'\xff'.join(bytes(chars.index(c) for c in l) for l in lines) + b'\xfe'
    margin = (342 - 24 * cellh) // 2        # YOFF in bios.c
    return struct.pack('>HHHH', (margin + top) * 64, rows, cellh * 64, len(bits)) + bits + text


boot = dri.parse(sys.argv[1])
cpm = dri.parse(sys.argv[2])
end = cpm['entry'] + cpm['tsize'] + cpm['dsize'] + cpm['bsize']
need = 128                  # K of memory, as Macs come
while need * 1024 - SCREEN < end:
    need *= 2
lines = ['Not enough memory: CP/M-68K needs a Macintosh with %s.'
         % ('%dMB' % (need // 1024) if need >= 1024 else '%dK' % need)]
if need > 512:
    lines.append('With 512K, use the 400K disk: cpm68kmac_400.dsk')

bb = bytearray(boot['text'] + boot['data'])
bb += message(lines, dri.parse(sys.argv[3])['data'])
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
open(OUT, 'wb').write(out)
print(f'CP/M at {base:#x}..{end:#x} (text {cpm["tsize"]:#x} data {cpm["dsize"]:#x} '
      f'bss {cpm["bsize"]:#x}), {syslen} bytes on disk')
