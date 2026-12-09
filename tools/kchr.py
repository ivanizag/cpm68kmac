#!/usr/bin/env python3
"""Take a keyboard layout out of a Macintosh System file, for the Plus keyboard.

    tools/kchr.py SYSTEM.BIN ID NAME DESCRIPTION > tools/keyboards/NAME.txt

SYSTEM.BIN is the System file in MacBinary (hcopy -m from hfsutils), ID the
number of its KCHR resource. What comes out is what each key of the Plus
keyboard types, as the System types it, for tools/keyboards/*.txt, which
tools/mkkeys.py makes the layout tables from. Only these files are part of
cpm68mac, not the System files they come from.

A KCHR is the table of characters by key code and modifiers that the System
uses. Written for Apple's later keyboards, it comes with an itlk that moves
keys about for each other kind of keyboard; the Plus keyboard is kind 11 in
it. Applied in that order, they give what the keycaps of the Plus say, as
checked against a Spanish one.

The file: a line per key, its code then the character it types plain, with
Shift, with Caps Lock, with Caps Lock and Shift, with Option and with Option
and Shift; -- for none, and an accent followed by * for a dead key. Then a
line per dead key: the accent, what it types on its own, and the letters it
goes with and what each makes.
"""
import struct, sys

PLUS = 11                       # the Plus keyboard, in itlk
SHIFT, CAPS, OPT = 2, 4, 8      # the modifiers, in the high byte
LAYERS = (0, SHIFT, CAPS, CAPS | SHIFT, OPT, OPT | SHIFT)
# the keys that type characters, not Return, Tab, Space or Backspace
KEYS = [k for k in range(0x33) if k not in (0x0a, 0x24, 0x30, 0x31)]   # $0a: ISO only


def rfork(path):
    d = open(path, 'rb').read()
    dlen, rlen = struct.unpack('>II', d[83:91])
    start = 128 + (dlen + 127) // 128 * 128
    return d[start:start + rlen]


def resources(r):
    doff, moff = struct.unpack('>II', r[0:8])
    m = r[moff:]
    toff = struct.unpack('>H', m[24:26])[0]
    t = m[toff:]
    out = {}
    for i in range(struct.unpack('>H', t[0:2])[0] + 1):
        typ, cnt, ref = struct.unpack('>4sHH', t[2 + 8 * i:10 + 8 * i])
        for j in range(cnt + 1):
            rid, _, attr = struct.unpack('>hHI', t[ref + 12 * j:ref + 12 * j + 8])
            off = doff + (attr & 0xffffff)
            out[(typ, rid)] = r[off + 4:off + 4 + struct.unpack('>I', r[off:off + 4])[0]]
    return out


def mac(c):
    return bytes([c]).decode('mac_roman')


def main():
    path, rid, name, desc = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    res = resources(rfork(path))
    k = res[(b'KCHR', rid)]
    mods = k[2:258]
    nt = struct.unpack('>H', k[258:260])[0]
    tables = [k[260 + 128 * i:388 + 128 * i] for i in range(nt)]
    p = 260 + 128 * nt
    dead = {}
    count = struct.unpack('>H', k[p:p + 2])[0]
    p += 2
    for _ in range(count):
        tn, key, nc = struct.unpack('>BBH', k[p:p + 4])
        p += 4
        comps = [(k[p + 2 * i], k[p + 2 * i + 1]) for i in range(nc)]
        p += 2 * nc
        dead[(tn, key)] = (k[p + 1], comps)
        p += 2
    remap = []
    if (b'itlk', rid) in res:
        d = res[(b'itlk', rid)]
        for i in range(struct.unpack('>H', d[:2])[0]):
            e = d[2 + 8 * i:10 + 8 * i]
            if struct.unpack('>H', e[:2])[0] == PLUS:
                remap.append(tuple(e[2:]))

    def char(m, key):
        for om, ok, mm, mk, nm, nk in remap:
            if m & mm == om and key & mk == ok:
                m, key = m & ~mm | nm, nk
                break
        t = mods[m]
        if (t, key) in dead:
            return mac(dead[(t, key)][0]) + '*'
        c = tables[t][key]
        return mac(c) if c > 32 and c not in (127, 0xca) else '--'   # $ca: no-break space

    print(f'# {desc}')
    print(f'# from KCHR {rid} of the System, for the Plus keyboard (tools/kchr.py)')
    print(f'name {name}')
    print('# key plain shift caps caps+shift option option+shift')
    for key in KEYS:
        print(f'key {key:02x} ' + ' '.join(char(m, key) for m in LAYERS))
    print('# dead key, alone, then letter and result pairs')
    done = set()
    for accent, comps in sorted(dead.values()):
        if accent in done:
            continue
        done.add(accent)
        pairs = ' '.join(mac(a) + mac(b) for a, b in comps if a != 32)
        alone = [mac(b) for a, b in comps if a == 32]
        print(f'dead {mac(accent)} {alone[0] if alone else mac(accent)} {pairs}')


if __name__ == '__main__':
    main()
