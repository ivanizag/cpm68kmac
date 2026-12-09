#!/usr/bin/env python3
"""Keyboard layouts for CP/M-68K on the Macintosh Plus.

    mkkeys.py bios US WHITE > KEYS.S   the BIOS default settings and layout
    mkkeys.py setup > LAYOUTS.S        every layout, for SETUP.68K

The ROM keyboard driver posts the raw key code of the key that went down in
the event record; the BIOS turns code and modifiers into a character with the
1024-byte layout table generated here (format below, mirrored in bios.c and
setup.c).  Characters are ISO 8859-1.

Layouts are written in terms of the raw key codes of the Plus keyboard.
Every country's Plus keyboard (M0110A) has the US shape, with the same keys
in the same places sending the same codes: only the keycaps differ.  None
has the key beside the left Shift ($0A) of Apple's later ISO keyboards.

What each country's keycaps say comes from Apple's own System 6, in
tools/keyboards/*.txt, taken out by tools/kchr.py: the System's KCHR resource
(characters by key code and modifiers), with the keys moved about as its
itlk resource says for keyboard type 11, the Plus.  That gives exactly the
keycaps of a real Spanish Plus keyboard, key for key.  The System files:
US 6.0.7 (KCHR 0), British 6.0.5 (KCHR 2) and Spanish 6.0.5 (KCHR 8) from
archive.org's all-mac-os-system-6-disk-images, German 6.0.5 (KCHR 3) and
French 6.0.4 (KCHR 1) from apple-mac-os-6-italiano-raccolta-di-mrgass.

The US and Spanish layouts are written out below, and checked against those
files.  The British, German and French ones are read from them, Option too,
as ISO 8859-1: what it lacks is left out (Option then gives Control), the
System 6 currency sign, which is now the euro, is the 8859-1 one, and dead ~
is a plain ~, as only the dead keys ` ´ ^ ¨ fit the table.

Modifiers: Command is Control.  In the US layout Option is Control too; in
the others Option gives characters the keycaps do not have (@ \\ | and so
on), and acts as Control on keys that give nothing with it.

Layout table (1024 bytes):
    0   name, 8 bytes, NUL padded
    8   flags: bit 0 = Option is Control; bit 1 = international layout
    16  plain[128]  144 shift[128]  272 option[128]  400 option-shift[128]
    528 control[128]: character with Command, $FF = the plain one
    656 accent[4]: the character each dead key ($80-$83) types on its own
    660 compose: (dead, letter, result) byte triples, ended by a 0
"""
import os
import sys

VIDEO = {'WHITE': 0, 'BLACK': 1}
DEAD = {'`': 0x80, '´': 0x81, '^': 0x82, '¨': 0x83}
SIZE = 1024


# US layout, virtual codes 0..$33
US_PLAIN = "asdfhgzxcv\0bqweryt123465=97-80]ou[ip\rlj'k;\\,/nm.\t `\b"
US_SHIFT = "ASDFHGZXCV\0BQWERYT!@#$^%+(&_*)}OU{IP\rLJ\"K:|<?NM>\t ~\b"

# keypad and arrows, virtual $40..$5F (the driver adds $40)
KEYPAD = {0x41: '.', 0x42: '\x1d', 0x46: '\b', 0x47: '\x1b', 0x48: '\x1f',
          0x4c: '\r', 0x4d: '\x1e', 0x4e: '-', 0x52: '0', 0x53: '1', 0x54: '2',
          0x55: '3', 0x56: '4', 0x57: '5', 0x58: '6', 0x59: '7', 0x5b: '8',
          0x5c: '9'}
# + * / = are sent as the arrows with Shift held
KEYPAD_SHIFT = {**KEYPAD, 0x46: '+', 0x42: '*', 0x4d: '/', 0x48: '='}

# virtual code of each US key, by its unshifted character
POS = {c: i for i, c in enumerate(US_PLAIN) if c != '\0'}

# Control by position, as on a US keyboard
CTRL_POS = {'[': 27, '\\': 28, ']': 29, '6': 30, '-': 31, '2': 0, ' ': 0}


def us():
    keys = {}
    for v, (p, s) in enumerate(zip(US_PLAIN, US_SHIFT)):
        if p != '\0':
            keys[v] = [p, s, None, None]
    return {'name': 'US', 'desc': 'United States', 'optctl': True,
            'intl': False, 'keys': keys}


KEYFILES = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        'keyboards')


def apple(name):
    """The keys of tools/keyboards/NAME.txt, made by tools/kchr.py: by key
    code, plain, shift, caps, caps-shift, option, option-shift, as 8859-1
    characters, 'DEAD' and the accent for a dead key, or None."""
    def char(c):
        if c == '--':
            return None
        if len(c) == 2 and c[1] == '*':
            return 'DEAD' + c[0] if c[0] in DEAD else c[0]
        c = {'€': '¤'}.get(c, c)  # System 6's $DB was the currency sign
        try:
            c.encode('latin-1')
        except UnicodeEncodeError:
            return None
        return c

    keys = {}
    with open(os.path.join(KEYFILES, name + '.txt'), encoding='utf-8') as f:
        for line in f:
            w = line.split()
            if w and w[0] == 'key':
                keys[int(w[1], 16)] = [char(c) for c in w[2:8]]
    return keys


def fromfile(name, desc):
    """A layout read whole from tools/keyboards: plain, shift, option and
    option-shift."""
    k = apple(name.lower())
    keys = us()['keys']
    for v, c in k.items():
        keys[v] = [c[0], c[1], c[4], c[5]]
    return {'name': name, 'desc': desc, 'optctl': False, 'intl': True,
            'keys': keys}


def uk():
    return fromfile('UK', 'British')


def de():
    return fromfile('DE', 'German')


def fr():
    return fromfile('FR', 'French')


def written(name, desc, changes):
    """A layout written as the US one with the keys in changes (US key:
    plain, shift, option, option-shift; a dead key is 'DEAD' and its
    accent) replaced."""
    lay = us()
    lay.update(name=name, desc=desc, optctl=False, intl=True)
    k = lay['keys']
    for key, chars in changes.items():
        c = [chars] if isinstance(chars, str) and len(chars) == 1 else list(chars)
        c = [x if x != ' ' or key == ' ' else None for x in c]
        k[POS[key]] = c + [None] * (4 - len(c))
    return lay


def es():
    """Spanish: the keycaps of the Spanish Mac Plus keyboard, key by key.
    Option is ours, as the keycaps show nothing for it: \\ | @ ~ where
    Apple's (legacy) Spanish layout has them, Option-6, 7, G and Ñ; < >
    with Option on , and .; the dead keys the keycaps lack, ` ^ ¨, and ª
    beside ´ º."""
    return written('ES', 'Spanish', {
        '`': 'çÇ',
        '1': '1¡', '2': '2¿', '3': '3#', '4': '4$', '5': '5%',
        '6': '6/\\', '7': '7&|', '8': '8*', '9': '9(', '0': '0)',
        '-': '-_', '=': '=+',
        '[': ['DEAD´', 'º', 'ª', 'DEAD¨'], ']': ['[', '{', 'DEAD`', 'DEAD^'],
        ';': 'ñÑ~', "'": ']}',
        ',': ',?<', '.': '.!>', '/': ';:', '\\': '\'"',
        'g': 'gG@'})


LAYOUTS = [us(), uk(), de(), fr(), es()]

# the keycaps of the written layouts are Apple's
for lay in LAYOUTS[0], LAYOUTS[4]:
    for v, c in apple(lay['name'].lower()).items():
        assert lay['keys'][v][:2] == c[:2], (lay['name'], hex(v), c)

COMPOSE = {'`': ('aeiouAEIOU', 'àèìòùÀÈÌÒÙ'),
           '´': ('aeiouyAEIOUY', 'áéíóúýÁÉÍÓÚÝ'),
           '^': ('aeiouAEIOU', 'âêîôûÂÊÎÔÛ'),
           '¨': ('aeiouyAEIOU', 'äëïöüÿÄËÏÖÜ')}


def code(c):
    if c is None:
        return 0
    if c.startswith('DEAD'):
        return DEAD[c[4:]]
    b = c.encode('latin-1')
    assert len(b) == 1, c
    return b[0]


def build(lay):
    tabs = [bytearray(128) for _ in range(4)]
    ctl = bytearray(b'\xff' * 128)
    for raw in range(128):
        if raw < 0x40:
            v = raw
            if v not in lay['keys']:
                continue
            chars = lay['keys'][v]
            for t in range(4):
                tabs[t][raw] = code(chars[t])
            p = chars[0]
            if p and len(p) == 1 and 'a' <= p <= 'z':
                ctl[raw] = ord(p) & 0x1f
            usp = US_PLAIN[v] if v < len(US_PLAIN) else '\0'
            if usp in CTRL_POS:
                ctl[raw] = CTRL_POS[usp]
        else:
            tabs[0][raw] = code(KEYPAD.get(raw))
            tabs[1][raw] = code(KEYPAD_SHIFT.get(raw))
    t = bytearray(SIZE)
    t[0:len(lay['name'])] = lay['name'].encode()
    t[8] = (1 if lay['optctl'] else 0) | (2 if lay['intl'] else 0)
    for i in range(4):
        t[16 + 128 * i:144 + 128 * i] = tabs[i]
    t[528:656] = ctl
    used = {b for tab in tabs for b in tab if 0x80 <= b <= 0x83}
    comp = bytearray()
    for acc, d in DEAD.items():
        t[656 + d - 0x80] = code(acc)
        if d in used:
            for a, r in zip(*COMPOSE[acc]):
                comp += bytes([d, code(a), code(r)])
    assert len(comp) < SIZE - 660
    t[660:660 + len(comp)] = comp
    return bytes(t)


def dcb(data):
    return ['\t.dc.b\t' + ','.join('$%02x' % b for b in data[i:i + 16])
            for i in range(0, len(data), 16)]


def main():
    out = ['*\tGenerated by tools/mkkeys.py, do not edit']
    if sys.argv[1] == 'bios':
        lay = next(l for l in LAYOUTS if l['name'] == sys.argv[2])
        out += ['*\tKey1Trans/Key2Trans and the default keyboard layout (%s).'
                % lay['name'],
                '*\tThe procedures only have to return non-zero for the ROM to',
                '*\tpost the key: cons_in translates it from the event record.',
                '\t.text', '\t.globl\t_key1tr,_key2tr',
                '_key1tr:', '_key2tr:', '\tmoveq\t#1,d0', '\trts',
                '*\tThe settings SETUP.68K changes and can save back here:',
                '*\tcfg (16 bytes) and the layout table kbd follow cfgsys.',
                '\t.data', '\t.globl\t_cfgsys,_cfg,_kbd', '\t.even',
                '_cfgsys: .dc.l\t0\t\t* filled in by biosinit: where CP/M starts',
                '_cfg:\t.dc.w\t1\t\t* version of this block',
                '\t.dc.w\t%d\t\t* video: 0 white background, 1 black' % VIDEO[sys.argv[3]],
                '\t.dc.w\t0,0,0,0,0,0\t* spare',
                '_kbd:'] + dcb(build(lay))
    else:
        out += ['*\tThe keyboard layouts SETUP.68K offers: how many, their',
                '*\tnames for the menu (24 bytes each), their tables.',
                '\t.data', '\t.globl\t_kbnum,_kbdesc,_kblist', '\t.even',
                '_kbnum:\t.dc.w\t%d' % len(LAYOUTS), '_kbdesc:']
        for lay in LAYOUTS:
            d = lay['desc'].encode('latin-1')[:23]
            out += dcb(d + bytes(24 - len(d)))
        out.append('_kblist:')
        for lay in LAYOUTS:
            out += ['*\t%s' % lay['name']] + dcb(build(lay))
    out.append('\t.end')
    print('\n'.join(out))


main()
