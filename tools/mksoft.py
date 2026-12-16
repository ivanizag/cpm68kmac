#!/usr/bin/env python3
"""Make a SCSI disk full of software for CP/M-68K on the Macintosh Plus.

    tools/mksoft.py OUT.HDA
    tools/mksoft.py --lisa OUT.IMAGE

Downloads the software, makes what has to be made (with the DRI tools under
m68, as the build does), and writes a disk with six CP/M partitions, which
are drives C: to H: when CP/M starts from its floppy with this disk on the
SCSI bus:

  C: SYSTEM        the programs of the boot disk and the rest of DRI's
                   utilities, Kermit, COM; DRI's distribution disks as they
                   came, in user areas 1 to 9; the sources of this CP/M in
                   user area 10, to rebuild it
  D: EDITORS       ED, MicroEMACS (two of them), TE
  E: LANGUAGES     for the 68000: Alcyon C, CBASIC, Pascal/MT+, SVS FORTRAN-77
                   and Pascal, EhBASIC, a user area each
  F: LANGUAGES-80  for CP/M-80, under COM: MBASIC, ALGOL-M, C/80, muLISP
  G: APPLICATIONS  WordStar 3.0 and dBASE II, under COM
  H: GAMES         Zork I, II and III, Enchanter, Adventure, Wumpus and more;
                   the Creative Computing BASIC games

Every drive and user area has a README.TXT, which says what is there, and
a SOURCES.TXT, which says where each file came from: the site and the
archive, with its SHA-256, the authors, and what was changed, if anything.  CP/M-80 programs run under COM,
the 8080 emulator for CP/M-68K: each has a small program of the same name
(src/run80/run80.s) that starts it, so ZORK1 runs COM ZORK1.  Only 8080
programs run: COM has no Z80.

Nothing downloaded goes into the repository, whatever its licence: it is
kept in build/soft/cache, shared with tools/getsoft.py, and every file is
checked against the SHA-256 it had when this script was written.

Run in the build container, with the boot disk, the DRI tools, EhBASIC and
RUN80.68K made: make softhd does it.

With --lisa it makes the same disk for the Lisa 2: a 10MB ProFile, as a
.image (tools/mklisa.py), whose six partitions are drives C: to H: there
too, with the Lisa's CP/M in its boot area (build/lisa, make lisa).  The
boot disk's programs are the Mac's but SETUP, which is the Mac's
own; user area 10 of C: has the sources of the Lisa's CP/M; DRI's
distribution disks are left out, to fit.  Each partition is as big as its
files, and the room left is shared among them as they are big.  make
lisasoft does it.
"""
import hashlib, io, os, shutil, subprocess, sys, textwrap, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cpmhd, getsoft
from getsoft import ROOT, SYS, fetch, member, dist, find_dist

LISA = False                # making the Lisa's disk, a ProFile (--lisa)
LSYS = os.path.join(ROOT, 'build', 'lisa')
MACONLY = ('SETUP.68K',)               # programs for the Mac alone

RETRO = 'http://www.retroarchive.org/cpm/'
DAVIDLY = ('https://raw.githubusercontent.com/davidly/m68/'
           'f1c2d7e11f299098a437a11783c3cdef443b73ba/')

getsoft.SOURCES.update({
    'zork123_80.zip': (RETRO + 'games/zork123_80.zip',
        '88525a3db436a29b41738eb6a724b6a09cbe69c61858dc126b8e7ad236e895b3'),
    'manygame.zip': (RETRO + 'games/manygame.zip',
        '0e7f893ea5c4aa194f091b5d844229b56beb16fd1ca73b2c983ac5e3ba7516fd'),
    'ccgames.zip': (RETRO + 'games/ccgames.zip',
        '864a981d170d52d5247333d3530ffc0cbf8f7a20ba0d6eb576d47a649a7c624d'),
    'WS30.ZIP': (RETRO + 'text/WS30.ZIP',
        '2d9cf91f1de90d3805038b134d48e8c714f062ed84924f04184d95a76f59ea6e'),
    'dbaseii.zip': (RETRO + 'dbase/dbaseii.zip',
        'ef9354f843ec08bab69da2ae5cc8488afef7c3085138cf6fbc0a6ed04afc4b61'),
    'ALGOL-M.ZIP': (RETRO + 'lang/ALGOL-M.ZIP',
        '262be9da41188223a842344bfd51865be206922857ee0162d8fcc2d028b42df3'),
    'c80v31.zip': (RETRO + 'lang/c80v31.zip',
        '4b92d3e0da55a33c7bb13ad6da15e93d8e2bd7883140d6ba78b5a4b0adc31df3'),
    'lisp80.zip': (RETRO + 'lang/lisp80.zip',
        '9d5db9644d6869836a3d91511f11b5eb8f97221f495adbca43969df51ecd3fc2'),
    # COM with the 8080 parity flag fixed by Jeffrey H. Johnson, and
    # MBASIC 5.03, from David Lee's m68 emulator
    'COM.68K': (DAVIDLY + 'com/COM.68K',
        '96a07111503b558de8d5c2b26e6c071138cd059344b7b77b123949041cdbfcac'),
    'MBASIC.COM': (DAVIDLY + 'com/MBASIC.COM',
        'faba5453f953d0493ba80d75c23093f76e70de40b60bb85fbee25e34fa973ccd'),
    'WUMPUS.C': (DAVIDLY + 'cpm/WUMPUS.C',
        'da45e3c4a151efd6e3248c34242a35922987269d42dbcf54fd04324b2e627cfd'),
    'E.C': (DAVIDLY + 'cpm/E.C',
        '44993b43eae3114298259362dc316ff9f76fa38e63b9f61da622dad0f02c0428'),
    'SIEVE.C': (DAVIDLY + 'cpm/SIEVE.C',
        'c50dcd6e930ca41fff0dc760378ff38663d03cea7af4834b2503aa756f284a6a'),
    'TTT.C': (DAVIDLY + 'cpm/TTT.C',
        'c79df55488f7e917bf9cf2f3c87264aca8ba581f39733a8e4d001015e3b7dd49'),
})

SEE_SOURCES = """
SOURCES.TXT, in every user area, says where each of its files came from.
"""

# Where the files come from: a paragraph for each origin of a file, put in
# the SOURCES.TXT of every user area that has one of its files.  For a
# download, the URL and the SHA-256 follow it.
ORIGINS = {
    'dri': """Digital Research: CP/M-68K 1.3, the distribution as DRI
published it in 1985, 68kv1_3.zip of The Unofficial CP/M Web Site,
http://www.cpm.z80.de/download/68kv1_3.zip.
Copyright (c) 1982-1985 Digital Research Inc.  DRDOS, Inc., the owner of
Digital Research's assets, granted the right to use, distribute and modify
CP/M and its derivatives in July 2022.  A .REL program is renamed .68K:
CP/M-68K runs it as it is.""",
    'm68dri': """Digital Research's CP/M-68K tools (AS68 with its symbol
table, the C compiler passes, LO68) as kept in David Lee's m68 emulator,
github.com/davidly/m68 (folder cpm), which the cpm68kmac build uses to
build this CP/M.  The DRI license above.""",
    'project': """cpm68kmac, CP/M-68K for the Macintosh Plus and the Lisa 2,
the CP/M this disk was made for: https://github.com/ivanizag/cpm68kmac (MIT
license).  Made by its build from its own sources.""",
    'made': """Written for this disk by tools/mksoft.py and
tools/getsoft.py of cpm68kmac (https://github.com/ivanizag/cpm68kmac).""",
    'me68k': """MicroEMACS, Dave G. Conroy's editor, in the CP/M-68K port
made by ENIC in 1997: me68k.zip, from
http://www.cpm.z80.de/download/me68k.zip.  The cpm68kmac build compiles
it with Alcyon C, set for this console.""",
    'te': """TE 1.73, by Miguel Garcia / FloppySoftware
(http://www.floppysoftware.es), GNU GPL 2: https://github.com/MiguelVis/te.
The cpm68kmac build adapts it to this console and to Alcyon C, and
compiles it.""",
    'ehbasic': """EhBASIC 3.52, Lee Davison's Enhanced BASIC for the 68000,
in the CP/M-68K port of Ignacio Teira's CP/M for the Atari ST:
https://github.com/teiram/atari-st-cpm (ports/ehbasic).  The cpm68kmac
build changes it to load anywhere in memory (tools/ehbasic.py) and
assembles it.""",
    'cb68.zip': """CBASIC Compiler CB68 for CP/M-68K, Digital Research,
from The Unofficial CP/M Web Site.""",
    'mtplus68.zip': """Pascal/MT+ 3.3 for CP/M-68K, Digital Research, from
The Unofficial CP/M Web Site.""",
    'svsftn.zip': """SVS FORTRAN-77 for CP/M-68K, Silicon Valley Software,
in the version patched to work, from The Unofficial CP/M Web Site.""",
    'svspas.zip': """SVS Pascal 2.1 for CP/M-68K, Silicon Valley Software,
in the version patched to work, from The Unofficial CP/M Web Site.""",
    'eraq68.zip': """ERAQ, erase with query, for CP/M-68K, from The
Unofficial CP/M Web Site.""",
    'comp68k.zip': """COMP, a file compare for CP/M-68K, from The
Unofficial CP/M Web Site.""",
    'kermit.rel': """Kermit for CP/M-68K, as built in the
juollila/cpm68k-amiga repository, CP/M-68K for the Amiga.""",
    'kermit.txt': """Kermit's notes, from the juollila/cpm68k-amiga
repository.""",
    'em.rel': """MicroEMACS 3.6, in the CP/M-68K port of Ignacio Teira's
CP/M for the Atari ST (ports/uemacs).""",
    'emacs.hlp': """MicroEMACS 3.6's help, from the Atari ST port.""",
    'COM.68K': """COM, the CP/M-80 emulator for CP/M-68K: it runs 8080
programs.  The version in David Lee's m68 emulator, with Jeffrey H.
Johnson's fix to the 8080 parity flag.""",
    'MBASIC.COM': """Microsoft BASIC-80 (MBASIC) for CP/M-80, from David
Lee's m68 emulator.""",
    'WUMPUS.C': """Hunt the Wumpus in C, from the CP/M examples of David
Lee's m68 emulator.""",
    'E.C': """The digits of e in C, from the CP/M examples of David Lee's
m68 emulator.""",
    'SIEVE.C': """The sieve of Eratosthenes in C, from the CP/M examples
of David Lee's m68 emulator.""",
    'TTT.C': """Tic-tac-toe in C, from the CP/M examples of David Lee's
m68 emulator.""",
    'zork123_80.zip': """Zork I, II and III, Infocom, the CP/M-80 releases,
from www.retroarchive.org.""",
    'manygame.zip': """A collection of CP/M games, from
www.retroarchive.org: Infocom's Enchanter with its configuration programs,
Adventure, Hunt, Star Trek, Pac-Man, BASIC games and two disks of the CP/M
User Group.""",
    'ccgames.zip': """The BASIC Computer Games of Creative Computing, David
H. Ahl's books, for Microsoft BASIC, from www.retroarchive.org.""",
    'WS30.ZIP': """WordStar 3.0, MicroPro International, from
www.retroarchive.org.""",
    'dbaseii.zip': """dBASE II 2.43, Ashton-Tate, from
www.retroarchive.org.""",
    'ALGOL-M.ZIP': """ALGOL-M, a compiler for CP/M-80 of a language like
ALGOL 60, from www.retroarchive.org.""",
    'c80v31.zip': """C/80 3.1, a C compiler for CP/M-80, The Software
Toolworks, from www.retroarchive.org.""",
    'lisp80.zip': """muLISP-80, The Soft Warehouse, from
www.retroarchive.org.""",
}

# the files of the DRI distribution and of m68's DRI tools, by SHA-256:
# a file on the disk that is one of them says so in SOURCES.TXT
KNOWN = {}
for top, origin, base in (('third_party/m68/cpm', 'm68dri', 'cpm/'),
                          ('third_party/dist', 'dri', '')):
    for d, _, names in sorted(os.walk(os.path.join(ROOT, top))):
        for f in sorted(names):
            data = open(os.path.join(d, f), 'rb').read()
            path = base + os.path.relpath(os.path.join(d, f), os.path.join(ROOT, top))
            # and as a CP/M disk gives it back, in whole 128-byte records
            pad = -len(data) % 128
            for form in (data, data + b'\0' * pad, data + b'\x1a' * pad):
                key = hashlib.sha256(form).hexdigest()
                if KNOWN.get(key, ('m68dri',))[0] == 'm68dri':  # DRI's first disk wins
                    KNOWN[key] = (origin, path)

# the member of a zip each file came from, when zipfiles took it
MEMBERS = {}

# WordStar 3.0 installed for the Heath H19, which the BIOS console follows:
# what INSTALL changes in WSU.COM, from 0100 (terminal H19, printer
# "teletype-like with backspace", no protocol, LST:)
WS_H19 = [
    (0x0090, '49424d2033313031205465726d696e616c2020202020202020202020',
             '4865617468206f72205a656e69746820483839205465726d696e616c'),
    (0x00b4, '492f4f204d6173746572202f204f2e452e4d2e205072696e74657220',
             '4261636b73706163696e67205454592d6c696b65207072696e746572'),
    (0x00d8, '224554582f41434b22202070726f746f636f6c20202020202020',
             '4e6f20636f6d6d756e69636174696f6e732070726f746f636f6c'),
    (0x016d, '000000', '021b4b'),
    (0x0174, '000000', '021b4d'),
    (0x017b, '000000', '021b4c'),
    (0x0184, '000000', '021b70'),
    (0x018b, '000000', '021b71'),
    (0x01ae, '10', '0a'),
    (0x01cf, '03091940', '02041020'),
    (0x02e9, '55', '20'),
    (0x0590, '0102', '0003'),
    (0x0629, '0500e601ee01', 'e500e640ee40'),
    (0x0634, '0400c9db0500e602ee0237c0db04', 'e000c9dbe500e601ee0137c0dbe0'),
    (0x0686, '01', '00'),
]


def text(s):
    return getsoft.text(s)


def zipfiles(zipname, prefix='', skip=()):
    """the files of a zip under prefix, as (NAME, data), names upper case;
    names that are no CP/M names are left out"""
    z = zipfile.ZipFile(io.BytesIO(fetch(zipname)))
    out = []
    for i in z.infolist():
        if i.is_dir() or not i.filename.startswith(prefix):
            continue
        name = os.path.basename(i.filename).upper()
        base, _, ext = name.partition('.')
        if not base or len(base) > 8 or len(ext) > 3 or name.startswith('-') or name in skip:
            continue
        if i.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            data = z.read(i)
        else:   # shrunk or imploded, as PKZIP 1 did: unzip still knows them
            if not shutil.which('unzip'):
                sys.exit('%s needs unzip: rebuild the container, with\n'
                         '  docker build -t cpm68mac-tools -f docker/Dockerfile .'
                         % zipname)
            data = subprocess.run(['unzip', '-p', os.path.join(getsoft.CACHE, zipname),
                                   i.filename], check=True, capture_output=True).stdout
        MEMBERS[zipname, hashlib.sha256(data).hexdigest()] = i.filename
        out.append((name, data))
    return out


class Area:
    """the files of a user area of a drive, and where each came from: an
    ORIGINS key and a note on what was done to it"""

    def __init__(self, title, origin=None):
        self.title, self.origin = title, origin
        self.files, self.info = {}, {}

    def add(self, name, data, origin=None, note=''):
        name = name.upper()
        if name in self.files:
            sys.exit('%s: %s twice' % (self.title, name))
        origin = origin or self.origin
        known = KNOWN.get(hashlib.sha256(data).hexdigest())
        if known and origin != 'made':
            origin, path = known
            if not note:
                note = path if os.path.basename(path) == name else path + ', renamed'
        if origin not in ORIGINS:
            sys.exit('%s: %s comes from nowhere known (%s)' % (self.title, name, origin))
        if not note and origin in getsoft.SOURCES:
            member = MEMBERS.get((origin, hashlib.sha256(data).hexdigest()))
            if member and member.upper() != name:
                note = member
        self.files[name] = data
        self.info[name] = (origin, note)

    def update(self, pairs, origin=None, made=()):
        """files, from origin but for those in made: written for the disk"""
        for n, d in (pairs.items() if isinstance(pairs, dict) else pairs):
            self.add(n, d, 'made' if n in made else origin)

    def add80(self, name, data, origin=None, note='', run=True):
        """a CP/M-80 program, with COM and a launcher of the same name"""
        self.add(name, data, origin, note)
        if 'COM.68K' not in self.files:
            self.add('COM.68K', fetch('COM.68K'), 'COM.68K')
        if run:
            base = name.split('.')[0]
            self.add(base + '.68K', run80(base), 'project',
                     'RUN80 (src/run80/run80.s): it runs COM %s' % base)

    def readme(self, s):
        self.add('README.TXT', text(s.rstrip('\n') + '\n' + SEE_SOURCES), 'made')

    def sources(self, where):
        """SOURCES.TXT: the files by origin"""
        out = ['SOURCES: where the files of %s came from' % where, '']
        self.info['SOURCES.TXT'] = ('made', '')
        names = sorted(self.info)
        for origin in sorted({o for o, _ in self.info.values()},
                             key=lambda o: list(ORIGINS).index(o)):
            out += textwrap.wrap(' '.join(ORIGINS[origin].split()), 72)
            if origin in getsoft.SOURCES:
                url, sha = getsoft.SOURCES[origin]
                out += ['  ' + url, '  SHA-256 ' + sha]
            for n in names:
                o, note = self.info[n]
                if o != origin:
                    continue
                lines = textwrap.wrap(note, 56) or ['']
                out.append(('  %-14s%s' % (n, lines[0])).rstrip())
                out += ['                ' + l for l in lines[1:]]
            out.append('')
        self.files['SOURCES.TXT'] = text('\n'.join(out))


def run80(name):
    prog = open(os.path.join(SYS, 'RUN80.68K'), 'rb').read()
    at = prog.find(b'@NAME80@')
    if at < 0:
        sys.exit('RUN80.68K has no name to patch')
    return prog[:at] + name.encode().ljust(8, b'\0') + prog[at + 8:]


def patch(data, changes, what):
    data = bytearray(data)
    for off, old, new in changes:
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        if data[off:off + len(old)] != old:
            sys.exit('cannot patch %s at %04x' % (what, off + 0x100))
        data[off:off + len(new)] = new
    return bytes(data)


def unsqueeze(data):
    """a file squeezed with SQ (CP/M's Huffman coder, .?Q?), as USQ makes
    it: the name it had, and the data"""
    if data[:2] != b'\x76\xff':
        sys.exit('not a squeezed file')
    end = data.index(b'\0', 4)
    name = data[4:end].decode('ascii').upper()
    at = end + 1
    count = data[at] | data[at + 1] << 8
    at += 2
    nodes = []
    for i in range(count):
        l, r = (int.from_bytes(data[at + j:at + j + 2], 'little', signed=True)
                for j in (0, 2))
        nodes.append((l, r))
        at += 4
    out, packed, node, bit = bytearray(), [], 0, 0
    while count:
        byte = data[at + bit // 8]
        node = nodes[node][(byte >> (bit % 8)) & 1]
        bit += 1
        if node < 0:
            c = -node - 1
            if c == 256:        # the end
                break
            packed.append(c)
            node = 0
    rep = False                 # runs: c, 90, n is n c's; 90, 0 is 90
    for c in packed:
        if rep:
            rep = False
            if c == 0:
                out.append(0x90)
            else:
                out.extend(out[-1:] * (c - 1))
        elif c == 0x90:
            rep = True
        else:
            out.append(c)
    return name, bytes(out)


def floppy():
    f = dict(cpmhd.floppyfiles(os.path.join(ROOT, 'cpm68kmac.dsk')))
    if LISA:
        for n in MACONLY:
            del f[n]
    return f


def compile_c(name, source):
    """a C program, compiled with Alcyon C and linked with CLIB, as C.SUB"""
    work = os.path.join(ROOT, 'build', 'soft', 'work', 'c-' + name.lower())
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    for f in ('CP68.68K', 'C068.68K', 'C168.68K', 'AS68.68K', 'AS68SYMB.DAT', 'LO68.68K'):
        shutil.copy(os.path.join(SYS, f), work)
    shutil.copy(os.path.join(ROOT, 'third_party', 'dist', 'DISK3', 'S.O'), work)
    shutil.copy(os.path.join(ROOT, 'third_party', 'dist', 'DISK3', 'CLIB'), work)
    for h in getsoft.C_HEADERS:
        shutil.copy(find_dist(h), work)
    open(os.path.join(work, name + '.C'), 'wb').write(source)
    for cmd in (['CP68.68K', name + '.C', name + '.I'],
                ['C068.68K', name + '.I', name + '.1', name + '.2', name + '.3', '-f'],
                ['C168.68K', name + '.1', name + '.2', name + '.S'],
                ['AS68.68K', '-l', '-u', name + '.S'],
                ['LO68.68K', '-r', '-u_nofloat', '-o', name + '.68K', 'S.O',
                 name + '.O', 'CLIB']):
        subprocess.run(['m68'] + cmd, check=True, cwd=work,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    path = os.path.join(work, name + '.68K')
    if not os.path.exists(path):
        sys.exit(name + '.C did not compile: see ' + work)
    return open(path, 'rb').read()


# --- C: SYSTEM --------------------------------------------------------

# where the programs of the boot disk come from, but those of the DRI
# distribution, which Area.add knows
FLOPPY = {
    'ME.68K': ('me68k', 'as on the boot disk'),
    'ME.TXT': ('me68k', 'its keys, as on the boot disk'),
    'TE.68K': ('te', 'as on the boot disk'),
    'SETUP.68K': ('project', 'src/setup, as on the boot disk'),
    'EJECT.68K': ('project', 'src/eject, as on the boot disk'),
}

# what is on each of DRI's disks, for the README.TXT of their user areas
DRI_DISKS = {
    1: """CP/M itself (CPM.SYS, for Motorola's EXORmacs) and the main
utilities: PIP, STAT, DDT, COPY, INIT, SD and RELOC.  README.TXT here is
DRI's own, with the changes of version 1.3; this note is DRI.TXT.""",
    2: """The assembler AS68, with AS68INIT, which makes its symbol table
AS68SYMB.DAT (AS68 -I AS68INIT), DDT for the 68010 and DUMP.""",
    3: """ED, the linker LO68, the C library CLIB, the floating point
libraries LIBE.A and LIBF.A, S.O (the start of a C program) and the
CLINK scripts.""",
    4: """CP68, the C preprocessor, and the C headers; AR68, the librarian;
NM68, which lists symbols; FIND and MORE, with MORE's source.""",
    5: """C068 and C168, the passes of the C compiler, and C.SUB.""",
    6: """LINK68, the linker of overlays, with LOADR.O and OVHDLR.O; SIZE68
and SENDC68; FORMAT, TERM and XFER86 for the EXORmacs, with their
sources.""",
    7: """The BIOS of the EXORmacs, in C (BIOS.C, BIOSA.S) and in assembly
(CBIOS.S, ERGBIOS.S), the loader BIOS, the boot blocks (BOOTER.S,
PUTBOOT) and CONFIG: the examples to write a BIOS from.""",
    8: """CPMLIB, the BDOS and CCP as a library to link a BIOS with (this
CP/M is linked with it), the loader CPMLDR and LDRLIB, and the scripts to
link them: CPM15000.SR is CP/M linked at $15000.""",
    9: """The same for an EXORmacs with its memory at $400: XBIOS,
XCPM.SYS, XCPMLDR.SYS, and CPM400.SR, CP/M linked at $400.""",
}

DRI_README = """DISK %d OF DRI'S CP/M-68K 1.3 DISTRIBUTION

This user area holds the files of DRI's disk %d, as they came.  Programs
are .REL files, which CP/M-68K runs once renamed .68K (REN NAME.68K=
NAME.REL, or RELOC NAME.REL NAME.68K, which makes them smaller).  The
CP/M-68K manuals, on www.cpm.z80.de, document them.

%s
"""


def drive_system():
    areas = {}
    a = Area('SYSTEM', 'dri')
    for n, d in sorted(floppy().items()):
        a.add(n, d, *FLOPPY.get(n, ('dri', '')))
    for rel in ('DISK6/SIZE68.REL', 'DISK4/NM68.REL', 'DISK6/SENDC68.REL'):
        a.add(os.path.basename(rel)[:-4] + '.68K', dist(rel))
    a.add('ERAQ.68K', member('eraq68.zip', 'ERAQ68.REL'), 'eraq68.zip', 'ERAQ68.REL')
    a.add('ERAQ.DOC', member('eraq68.zip', 'ERAQ68.DOC'), 'eraq68.zip', 'ERAQ68.DOC')
    a.add('COMP.68K', member('comp68k.zip', 'comp68.rel'), 'comp68k.zip', 'comp68.rel')
    a.add('COMP.DOC', member('comp68k.zip', 'comp68.doc'), 'comp68k.zip', 'comp68.doc')
    a.add('KERMIT.68K', fetch('kermit.rel'), 'kermit.rel', 'kermit.rel')
    a.add('KERMIT.TXT', fetch('kermit.txt'), 'kermit.txt')
    a.add('COM.68K', fetch('COM.68K'), 'COM.68K')
    a.add('HELLO.COM', getsoft.hello_com(), 'made',
          'an 8080 program that says hello, to try COM')
    a.readme(LISA_README_SYSTEM if LISA else README_SYSTEM)
    areas[0] = a
    for n in range(1, 1 if LISA else 10):      # not on the Lisa's 10MB
        d = Area('SYSTEM %d' % n, 'dri')
        path = os.path.join(ROOT, 'third_party', 'dist', 'DISK%d' % n)
        for f in sorted(os.listdir(path)):
            d.add(f, open(os.path.join(path, f), 'rb').read())
        readme = DRI_README % (n, n, '\n'.join(textwrap.wrap(' '.join(DRI_DISKS[n].split()),
                                                              72)))
        if n == 1:      # DRI's own README.TXT is there
            d.add('DRI.TXT', text(readme + SEE_SOURCES), 'made')
        else:
            d.readme(readme)
        areas[n] = d
    s = Area('SYSTEM 10', 'm68dri')
    if LISA:
        sysdir, bios = LSYS, (('LBIOS.C', 'src/lisa/lbios.c'),
                              ('LBIOSA.S', 'src/lisa/lbiosa.s'),
                              ('FONT.S', 'the font, made by tools/lisafont.py'),
                              ('KEYS.S', 'the keyboard layout, made by tools/lisakeys.py'))
        others = ('src/lisa/lboot.s', 'src/eject/eject.c', 'src/run80/run80.s')
    else:
        sysdir, bios = SYS, (('BIOS.C', 'src/bios/bios.c'), ('BIOSA.S', 'src/bios/biosa.s'),
                             ('FONT.S', 'the font, made by tools/mkfont.py or tools/mkmacfont.py'),
                             ('KEYS.S', 'the keyboard layouts, made by tools/mkkeys.py'))
        others = ('src/setup/setup.c', 'src/eject/eject.c', 'src/run80/run80.s',
                  'src/boot/boot.s')
    for f, src in bios + (('VERSION.S', 'the version shown at boot, made by tools/mkversion.py'),):
        s.add(f, cpmtext(open(os.path.join(sysdir, f), 'rb').read()), 'project',
              src + ', as built into CPM.SYS, in CP/M text')
    for f in ('CPMLIB', 'CLIB', 'AS68SYMB.DAT'):
        s.add(f, open(os.path.join(sysdir, f), 'rb').read())
    # the Mac's are m68's, linked for its TPA at $7B00, which the Mac's
    # TPA has room for; the Lisa's TPA is above CP/M, so it gets DRI's,
    # which the loader relocates
    for f in ('CP68', 'C068', 'C168', 'AS68', 'LO68'):
        if LISA:
            s.add(f + '.68K', open(find_dist(f + '.REL'), 'rb').read())
        else:
            s.add(f + '.68K', open(os.path.join(sysdir, f + '.68K'), 'rb').read())
    s.add('RELOC.68K', dist('DISK1/RELOC.REL'))
    for f in others:
        s.add(os.path.basename(f), cpmtext(open(os.path.join(ROOT, f), 'rb').read()),
              'project', f + ', in CP/M text')
    s.add('MAKE.SUB', text(LISA_MAKE_SUB if LISA else MAKE_SUB), 'made',
          'the steps of the cpm68kmac Makefile')
    s.readme(LISA_README_SOURCES if LISA else README_SOURCES)
    areas[10] = s
    return areas


def cpmtext(data):
    return data.replace(b'\n', b'\r\n') + b'\x1a'


MAKE_SUB = '''cp68 bios.c bios.i
c068 bios.i bios.1 bios.2 bios.3
era bios.i
c168 bios.1 bios.2 bios.s
era bios.1
era bios.2
as68 -l -u -s c: -f c: bios.s
as68 -l -u -s c: -f c: biosa.s
as68 -l -u -s c: -f c: font.s
as68 -l -u -s c: -f c: keys.s
as68 -l -u -s c: -f c: version.s
lo68 -r -ucpm -o cpm.rel cpmlib biosa.o bios.o font.o keys.o version.o clib
reloc -be8000 cpm.rel cpm.sys
'''

LISA_MAKE_SUB = '''cp68 lbios.c lbios.i
c068 lbios.i lbios.1 lbios.2 lbios.3
era lbios.i
c168 lbios.1 lbios.2 lbios.s
era lbios.1
era lbios.2
as68 -l -u -s c: -f c: lbios.s
as68 -l -u -s c: -f c: lbiosa.s
as68 -l -u -s c: -f c: font.s
as68 -l -u -s c: -f c: keys.s
as68 -l -u -s c: -f c: version.s
lo68 -r -ucpm -o cpm.rel cpmlib lbiosa.o lbios.o font.o keys.o version.o clib
reloc -b2000 cpm.rel cpm.sys
'''

README_SYSTEM = '''CP/M-68K SOFTWARE DISK

This SCSI disk has six CP/M drives, each with a README.TXT:

  C: SYSTEM        CP/M's programs and DRI's utilities (this drive)
  D: EDITORS       ED, ME, EM, TE
  E: LANGUAGES     68000 compilers: C, CBASIC, Pascal/MT+, FORTRAN-77,
                   SVS Pascal, EhBASIC; one per user area
  F: LANGUAGES-80  CP/M-80 languages, under COM: MBASIC, ALGOL-M, C/80,
                   muLISP
  G: APPLICATIONS  WordStar 3.0 and dBASE II, under COM
  H: GAMES         Zork, Enchanter, Adventure, Wumpus, BASIC games

CP/M looks for a program only on the current drive.  A program on another
drive runs with its drive in front: C:STAT, C:PIP.  USER n changes to user
area n; DIR shows only the files of the current area.  TYPE README.TXT on
each drive and area says what is there.

On this drive, user area 0:

PIP STAT ED DDT DUMP COPY INIT SD RELOC MORE FIND SETUP EJECT ME TE
            the programs of the boot disk (see the main README)
SIZE68 NM68 SENDC68
            DRI's tools to look at programs: the sizes of the segments,
            the symbols, and Motorola S-records
ERAQ        erases files, asking for each: ERAQ *.BAK
COMP        compares two files: COMP A.TXT B.TXT
KERMIT      file transfer over the modem port: KERMIT.TXT
COM         runs CP/M-80 programs on an 8080 emulator: COM HELLO

User areas 1 to 9 hold DRI's nine CP/M-68K 1.3 distribution disks as they
came (programs as .REL files: RELOC makes them .68K).  User area 10 holds
the sources of this CP/M, to rebuild CPM.SYS: see its README.TXT.
'''

LISA_README_SYSTEM = (README_SYSTEM
    .replace('This SCSI disk has six CP/M drives', 'This ProFile has six CP/M drives')
    .replace('FIND SETUP EJECT ME TE', 'FIND EJECT ME TE')
    .replace('the programs of the boot disk (see the main README)',
             'the programs of the Mac\'s boot disk (see the main\n'
             '            README), but SETUP, which is the Mac\'s')
    .replace('''User areas 1 to 9 hold DRI's nine CP/M-68K 1.3 distribution disks as they
came (programs as .REL files: RELOC makes them .68K).  User area 10 holds''',
             '''DRI's nine CP/M-68K 1.3 distribution disks are on the Mac's software
disk, not on this one, for it to fit a 10MB ProFile.  User area 10 holds'''))

README_SOURCES = '''THE SOURCES OF CP/M-68K FOR THE MACINTOSH PLUS

BIOS.C BIOSA.S FONT.S KEYS.S VERSION.S are the BIOS of the CP/M this disk
was made for, with the font, keyboard layout and version it was built with.
SUBMIT MAKE compiles and links them with CPMLIB, DRI's BDOS and CCP, into
CPM.SYS at $E8000: the same file as on the boot disk, byte for byte.  It runs on
C: (AS68 -s c: finds its AS68SYMB.DAT here, not in user area 0).  Putting it on
a disk is not done here: the build on a PC does that.

SETUP.C EJECT.C RUN80.S BOOT.S are the sources of SETUP, EJECT, the
CP/M-80 launcher of this disk and the Mac boot blocks.  The whole project
is at https://github.com/ivanizag/cpm68kmac
'''

LISA_README_SOURCES = '''THE SOURCES OF CP/M-68K FOR THE LISA 2

LBIOS.C LBIOSA.S FONT.S KEYS.S VERSION.S are the BIOS of the CP/M this
disk was made for, with the font, keyboard layout and version it was built
with.  SUBMIT MAKE compiles and links them with CPMLIB, DRI's BDOS and CCP,
into CPM.SYS at $2000: the same file as the build makes, byte for byte.  It
runs on C: (AS68 -s c: finds its AS68SYMB.DAT here, not in user area 0).
Putting it on a disk is not done here: the build on a PC does that, and
writes the end of CP/M into it for the BIOS (tools/mklisa.py).

LBOOT.S EJECT.C RUN80.S are the sources of the Lisa's boot block, of
EJECT and of the CP/M-80 launcher of this disk.  The whole project is at
https://github.com/ivanizag/cpm68kmac
'''


# --- D: EDITORS -------------------------------------------------------

def drive_editors():
    a = Area('EDITORS')
    f = floppy()
    a.add('ED.68K', dist('DISK3/ED.REL'))
    for n in ('ME.68K', 'ME.TXT', 'TE.68K'):
        a.add(n, f[n], *FLOPPY[n])
    # it looks for EMACS.RC and EMACS.HLP on the current drive, in user 0
    # there, then on A: (in this user area, then user 0): with no floppy
    # in A:, as when CP/M started from this disk, that stops at a disk
    # error.  User 0 of the current drive in place of A:
    em = getsoft.microemacs()
    paths = b'\x000:\x00a:\x000a:\x00'
    if em.count(paths) != 1:
        sys.exit('MicroEMACS: its search paths are not where they were')
    em = em.replace(paths, b'\x000:\x000:\x000:\x00\x00')
    a.add('EM.68K', em, 'em.rel',
          'em.rel, with three changes: characters go out through the BIOS whole, '
          'the screen has 24 lines, and it does not look for its files on A:')
    a.add('EMACS.HLP', fetch('emacs.hlp'), 'emacs.hlp')
    a.readme('''EDITORS

ED          DRI's line editor.  ED FILE.TXT; the CP/M-68K manuals tell
            its commands.
ME          MicroEMACS 3.6 for this console (ME.TXT has the keys).
EM          MicroEMACS 3.6 as built for the Atari ST (EMACS.HLP).
TE          Miguel Garcia's small editor with WordStar keys.

WordStar is on G:.
''')
    return {0: a}


# --- E: LANGUAGES (68000) ---------------------------------------------

def getsoft_readme(data):
    """a README.TXT of tools/getsoft.py, without its credits: SOURCES.TXT
    says it better"""
    t = data.decode('latin-1').replace('\r\n', '\n').rstrip('\x1a')
    return t.split('Where these came from')[0]


def drive_languages():
    areas = {}
    c = Area('C', 'm68dri')
    files = getsoft.disk_c()
    files.pop('README.TXT')
    c.update(files, made=('HELLO.C', 'C.SUB', 'CF.SUB'))
    for n in ('WUMPUS.C', 'E.C', 'SIEVE.C', 'TTT.C'):
        c.add(n, cpmtext(fetch(n).replace(b'\r\n', b'\n')), n, 'in CP/M text')
    c.add('NM68.68K', dist('DISK4/NM68.REL'))
    c.add('AR68.68K', dist('DISK4/AR68.REL'))
    c.add('LINK68.68K', dist('DISK6/LINK68.REL'))
    c.add('SIZE68.68K', dist('DISK6/SIZE68.REL'))
    c.readme('''LANGUAGES FOR THE 68000

One language in each user area: USER n goes there.

  0  Alcyon C, DRI's C compiler, with its assembler and linker (here)
  1  CBASIC, DRI's BASIC compiler
  2  Pascal/MT+, DRI's Pascal
  3  SVS FORTRAN-77
  4  SVS Pascal
  5  EhBASIC

Each has a README.TXT.  Here, in user area 0:

SUBMIT C HELLO compiles HELLO.C into HELLO.68K; then HELLO runs it.
C.SUB has the steps: CP68 (preprocessor), C068 and C168 (compiler),
AS68 (assembler) and LO68 (linker, with S.O, the start-up, and CLIB).
A program with float or double numbers needs SUBMIT CF, which links the
floating point library LIBF.A too.  AR68 makes libraries, NM68 lists
symbols, LINK68 is the other linker (for CBASIC and Pascal/MT+).

Examples: WUMPUS.C, Hunt the Wumpus (WUMPUS.68K is on H:); E.C, the
digits of e; SIEVE.C, primes; TTT.C, tic-tac-toe played to the end.  The
C Programming Guide for CP/M-68K documents the compiler.
''')
    areas[0] = c
    for u, title, zipname, files, sub in (
            (1, 'CBASIC', 'cb68.zip', getsoft.disk_cbasic(), 'CB.SUB'),
            (2, 'PASCAL/MT+', 'mtplus68.zip', getsoft.disk_pascalmt(), 'MT.SUB')):
        a = Area(title, zipname)
        readme = getsoft_readme(files.pop('README.TXT'))
        a.update(files, made=(sub, 'HELLO.BAS'))
        a.readme(readme)
        areas[u] = a
    for u, title, zipname, files, sub in (
            (3, 'FORTRAN', 'svsftn.zip', getsoft.disk_fortran(), 'F.SUB'),
            (4, 'SVS PASCAL', 'svspas.zip', getsoft.disk_svspascal(), 'P.SUB')):
        a = Area(title, zipname)
        first = getsoft_readme(files.pop('README.TXT')).split('\n')[0]
        files[sub] = files[sub].replace(b'a:', b'')
        a.update(files, made=(sub,))
        a.add('LO68.68K', dist('DISK3/LO68.REL'))
        a.add('S.O', dist('DISK3/S.O'))
        a.add('CLIB', dist('DISK3/CLIB'))
        a.readme(first + '''

SUBMIT %s EXAMPLE compiles EXAMPLE.%s into EXAMPLE.68K, and EXAMPLE runs
it.  %s has the steps: the compiler, CODE (the code generator), ULINKER
(the SVS libraries) and DRI's LO68, which makes the program.  LO68
reports __optoff as undefined: a C library module refers to it, and the
program runs all the same.  The manual is on www.cpm.z80.de.
''' % (sub[0], 'FOR' if u == 3 else 'PAS', sub))
        areas[u] = a
    b = Area('EHBASIC')
    b.add('EHBASIC.68K', open(os.path.join(SYS, 'EHBASIC.68K'), 'rb').read(), 'ehbasic',
          'as cpm68kmac builds it (make BASIC=1 puts it on the boot disk)')
    b.readme('''EHBASIC: Lee Davison's Enhanced BASIC for the 68000

EHBASIC starts it.  BASIC lines with numbers make a program; RUN runs it,
LIST lists it, NEW clears it.  It is all upper case.  SAVE and LOAD ask
for a name, of up to 8 letters, and keep the program in NAME.BAS.  ^C
stops a program, ^Z goes back to CP/M.  MBASIC, under COM on F:, runs the
programs of the old BASIC books better.
''')
    areas[5] = b
    return areas


# --- F: LANGUAGES-80 --------------------------------------------------

def drive_languages80():
    areas = {}
    m = Area('MBASIC')
    m.add80('MBASIC.COM', fetch('MBASIC.COM'), 'MBASIC.COM')
    m.readme('''LANGUAGES FOR CP/M-80, under COM, the 8080 emulator

One language in each user area: USER n goes there.

  0  MBASIC, Microsoft BASIC-80 5.03 (here)
  1  ALGOL-M
  2  C/80 3.1, The Software Toolworks
  3  muLISP-80

Each name runs its program: MBASIC is COM MBASIC.  Each area has its own
copy of COM.68K, which has to be with the program.

MBASIC: MBASIC alone gives the Ok prompt; MBASIC NAME runs NAME.BAS.
SYSTEM goes back to CP/M.  The BASIC games on H: run with it.
''')
    areas[0] = m
    a = Area('ALGOL-M', 'ALGOL-M.ZIP')
    for n, d in zipfiles('ALGOL-M.ZIP', skip=('PIP.COM', 'LIST.COM')):
        if n in ('ALGOLM.COM', 'RUNALG.COM'):
            a.add80(n, d)
        else:
            a.add(n, d)
    a.readme('''ALGOL-M, a compiler for an ALGOL 60 like language, for CP/M-80

ALGOLM HANOI compiles HANOI.ALG into HANOI.INT; RUNALG HANOI runs it.
ALGINTRO.TXT and ALGSTART.TXT tell more; the .ALG files are examples.
''')
    areas[1] = a
    c = Area('C/80', 'c80v31.zip')
    for n, d in zipfiles('c80v31.zip', skip=('PIP.COM',)):
        if n.endswith('.COM'):
            c.add80(n, d)
        else:
            c.add(n, d)
    c.readme('''C/80 3.1, a C compiler for CP/M-80 by The Software Toolworks

C HELLO compiles HELLO.C into HELLO.ASM; AS HELLO assembles it into
HELLO.COM; COM HELLO runs it.  INFO.TXT tells more.
''')
    areas[2] = c
    l = Area('MULISP', 'lisp80.zip')
    for n, d in zipfiles('lisp80.zip'):
        if n.endswith('.COM'):
            l.add80(n, d)
        else:
            l.add(n, d)
    l.readme('''muLISP-80, The Soft Warehouse's LISP for CP/M-80

MULISP starts it.  The .LIB files are LISP programs it loads with
(RDS NAME LIB): DOCTOR, ANIMAL and more.  NOTE tells more.
''')
    areas[3] = l
    return areas


# --- G: APPLICATIONS --------------------------------------------------

def drive_applications():
    a = Area('APPLICATIONS', 'WS30.ZIP')
    ws = dict(zipfiles('WS30.ZIP'))
    ws.pop('WS.COM')            # as it came: for no terminal
    a.add80('WS.COM', patch(ws['WSU.COM'], WS_H19, 'WordStar'), 'WS30.ZIP',
            'WSU.COM, installed as WordStar\'s INSTALL does for a Heath H19, a '
            'teletype-like printer and no protocol: the changes are in '
            'tools/mksoft.py')
    a.add80('INSTALL.COM', ws.pop('INSTALL.COM'))
    a.update(ws)
    for n, d in zipfiles('dbaseii.zip'):
        if n in ('DBASE.COM',):
            a.add80(n, d, 'dbaseii.zip')
        elif n.endswith('.ZIP') or n.endswith('.ZPR') or n.startswith('ZIP'):
            continue
        else:
            a.add(n, d, 'dbaseii.zip')
    a.readme('''APPLICATIONS for CP/M-80, under COM

WS          WordStar 3.0, installed for this console (as a Heath H19).
            WS FILE.TXT, or WS and D for a document.  ^K D saves and goes
            back to the menu, X leaves.  The Command key is Control.
            INSTALL makes another WS.COM from WSU.COM.
DBASE       dBASE II 2.43, Ashton-Tate's database.  At the dot prompt:
            CREATE, USE, LIST, APPEND, QUIT.  The .CMD files are its
            programs for making forms and reports.
''')
    return {0: a}


# --- H: GAMES ---------------------------------------------------------

def drive_games():
    areas = {}
    g = Area('GAMES', 'manygame.zip')
    zork = dict(zipfiles('zork123_80.zip'))
    for n in ('ZORK1', 'ZORK2', 'ZORK3'):
        g.add80(n + '.COM', zork[n + '.COM'], 'zork123_80.zip')
        g.add(n + '.DAT', zork[n + '.DAT'], 'zork123_80.zip')
    many = dict(zipfiles('manygame.zip', 'ZORK/'))
    # configured for the Heath H19 as Infocom's EZENITH.COM does: its
    # first two records, which hold the settings, over the game's
    g.add80('ENCHANTE.COM', many['EZENITH.COM'][:256] + many['ENCHANTE.COM'][256:],
            note='ZORK/ENCHANTE.COM, set for the Heath H19 as running ZORK/EZENITH.COM '
            'does: the first 256 bytes of EZENITH.COM over it')
    g.add('ENCHANTE.DAT', many['ENCHANTE.DAT'])
    for n, d in zipfiles('manygame.zip', 'ADVENT~2/', skip=('USQ.COM', 'MAKEADV.BAS',
                                                            'ADVEN80.MAC', 'ADVEN80.DOC',
                                                            'SAMPADV.AQV')):
        if n == 'ADVENTUR.COM':
            g.add80(n, d)
        elif n == 'ADVENTUR.MQG':
            g.add(*unsqueeze(d), note='ADVENT~2/ADVENTUR.MQG, unsqueezed')
        else:
            g.add(n, d)
    for n, d in zipfiles('manygame.zip', 'GAMES/'):
        if n in ('HUNT.COM', 'STAR.COM', 'PACMAN95.COM'):
            g.add80(n, d)
        elif n in ('HUNT.DOC', 'PACMAN.DOC'):
            g.add(n, d)
    g.add('WUMPUS.68K', compile_c('WUMPUS', fetch('WUMPUS.C')), 'WUMPUS.C',
          'compiled with Alcyon C and linked with CLIB by tools/mksoft.py')
    g.readme('''GAMES

ZORK1 ZORK2 ZORK3
            Infocom's Zork trilogy, the CP/M-80 versions, under COM.
            SAVE and RESTORE keep a game on the disk; QUIT leaves.
ENCHANTE    Infocom's Enchanter, the version for the Heath H19.
ADVENTUR    Colossal Cave Adventure, the 350 point version.  It asks for
            three digits to start its random numbers.  ADVENTUR.DOC.
WUMPUS      Hunt the Wumpus, a native 68000 program (source on E:).
HUNT        another Wumpus hunt, for CP/M-80 (HUNT.DOC).
STAR        Star Trek, for CP/M-80.
PACMAN95    Pac-Man for the Heath H19 (PACMAN.DOC).

User area 1 has the BASIC games of Creative Computing, and user area 2
more BASIC games: USER 1, then MBASIC NAME runs NAME.BAS.
''')
    areas[0] = g
    b = Area('BASIC GAMES', 'ccgames.zip')
    b.add80('MBASIC.COM', fetch('MBASIC.COM'), 'MBASIC.COM')
    names = []
    for n, d in zipfiles('ccgames.zip', 'DISK1/') + zipfiles('ccgames.zip', 'DISK2/'):
        if n == 'MENU.BAS' or n in b.files:
            continue
        b.add(n, d)
        names.append(n[:-4])
    b.readme('''BASIC GAMES of Creative Computing, from David Ahl's books

MBASIC NAME runs NAME.BAS under Microsoft BASIC, on COM; SYSTEM at the Ok
prompt goes back to CP/M.  The games:

''' + wrap(names) + '\n')
    areas[1] = b
    c = Area('MORE BASIC GAMES', 'manygame.zip')
    c.add80('MBASIC.COM', fetch('MBASIC.COM'), 'MBASIC.COM')
    names = []
    for n, d in zipfiles('manygame.zip', 'GAMES/'):
        if n.endswith('.BAS'):
            c.add(n, d)
            names.append(n[:-4])
        elif n == 'MONSTER.DOC':
            c.add(n, d)
    users = dict(zipfiles('manygame.zip', 'GAMES&~6/D2/'))
    c.add('BIGTREK.BAS', users['BIGTREK.BAS'])
    names.append('BIGTREK')
    c.add('TREKINFO.DOC', users['TREKINFO.DOC'])
    c.add80('OTHELLO.COM', dict(zipfiles('manygame.zip', 'GAMES&~6/D1/'))['OTHELLO.COM'])
    c.readme('''MORE BASIC GAMES

MBASIC NAME runs NAME.BAS: ''' + ', '.join(names) + '''.
MONSTER.DOC tells about MONSTER, TREKINFO.DOC about BIGTREK.

OTHELLO     Othello against the computer, for CP/M-80.
''')
    areas[2] = c
    return areas


def wrap(names):
    lines, line = [], ''
    for n in names:
        if len(line) + 10 > 72:
            lines.append(line.rstrip())
            line = ''
        line += n.ljust(10)
    return '\n'.join(lines + [line.rstrip()])


DRIVES = [
    ('SYSTEM', 16, drive_system),
    ('EDITORS', 8, drive_editors),
    ('LANGUAGES', 16, drive_languages),
    ('LANGUAGES-80', 8, drive_languages80),
    ('APPLICATIONS', 8, drive_applications),
    ('GAMES', 16, drive_games),
]


def lisa_sizes(every, total):
    """the 512-byte blocks of each of the Lisa's partitions, in whole
    tracks, total in all: each what its files take, in the 4K blocks of a
    partition under 16M, with its directory (1024 entries, 32K), then the
    room left shared among them as they are big"""
    need = [64 + sum(-(-len(d) // 4096) * 8 for _, _, d in items) for items in every]
    room = total - sum(need)
    if room < 16 * len(need):
        sys.exit('the files take %dK, more than the %dK of the ProFile'
                 % (sum(need) // 2, total // 2))
    sizes = [(n + room * n // sum(need)) & ~15 for n in need]
    sizes[0] += (total - sum(sizes)) & ~15     # what rounding left, to C:
    return sizes


def main():
    global LISA
    args = sys.argv[1:]
    if args[:1] == ['--lisa']:
        LISA = True
        getsoft.MACHINE = 'Lisa 2'
        args = args[1:]
    if len(args) != 1:
        sys.exit(__doc__.split('\n')[2].strip())
    out = args[0]
    drives = [(name, mb, make()) for name, mb, make in DRIVES]
    for n, (name, mb, areas) in enumerate(drives):
        for u, a in areas.items():
            a.sources('%s: (%s), user area %d' % (chr(ord('C') + n), name, u))
    every = [[(u, f, d) for u, a in sorted(areas.items()) for f, d in sorted(a.files.items())]
             for _, _, areas in drives]
    if LISA:
        # a program linked to one place, without its relocation bits
        # (601A, $FFFF after the header), loads only where the TPA has it:
        # the Lisa's starts above CP/M
        low = [f for items in every for u, f, d in items
               if f.endswith('.68K') and d[:2] == b'\x60\x1a' and d[26:28] == b'\xff\xff'
               and int.from_bytes(d[22:26], 'big') < 0x20000]
        if low:
            sys.exit('linked below the Lisa\'s TPA: ' + ' '.join(low))
    if LISA:
        import mklisa
        sizes = lisa_sizes(every, mklisa.PROFILE10 - mklisa.BOOTAREA)
        drives = [(name, n / 2048, areas) for (name, _, areas), n in zip(drives, sizes)]
        mklisa.profile(out, os.path.join(LSYS, 'PROTRK.BIN'), mklisa.PROFILE10,
                       [(name, n, items)
                        for (name, _, _), n, items in zip(drives, sizes, every)],
                       'CP/M-68K software')
    else:
        cpmhd.new(out, [mb for name, mb, _ in drives],
                  (os.path.join(SYS, 'BOOTTRK.BIN'), os.path.join(SYS, 'HDBOOT.O')),
                  [name for name, mb, _ in drives])
        for n, items in enumerate(every):
            cpmhd.copyin(out, n, items)
    for n, ((name, mb, _), items) in enumerate(zip(drives, every)):
        size = sum(len(d) for _, _, d in items)
        print('%s: %-12s %3d files, %5dK of %dK' % (chr(ord('C') + n), name, len(items),
                                                   size // 1024, mb * 1024))


if __name__ == '__main__':
    main()
