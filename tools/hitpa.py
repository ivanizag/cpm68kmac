#!/usr/bin/env python3
"""Make a DRI program translated from PL/M read the top of its TPA whole.

    hitpa.py IN OUT

DRI's PL/M-68K start-up (in PIP, at $1018) keeps the top of the TPA from
the base page with MOVE.W 4(A0),abs.L: only its high word, in the high word
of a long it later compares as one.  That rounds the top down to 64K, which
does no harm on a Plus, where it is near 1MB, but makes it 0 on a 128K,
where CP/M ends below $10000, and PIP then says NO MEMORY SPACE for any
copy.  This makes the instruction a MOVE.L ($33E8 to $23E8): the operands
and so the relocation stay as they were.  Used for the 400K disk.
"""
import sys

sys.path.insert(0, __file__.rsplit('/', 1)[0])
import dri

OFF = 0x18                      # in the text, after the JMP to the start-up

o = dri.parse(sys.argv[1])
d = bytearray(o['raw'])
at = o['hdr'] + OFF
if d[at:at + 4] != bytes.fromhex('33e80004'):
    raise SystemExit('%s: no MOVE.W 4(A0) at text+%#x' % (sys.argv[1], OFF))
d[at] = 0x23
open(sys.argv[2], 'wb').write(d)
