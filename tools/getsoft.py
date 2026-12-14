#!/usr/bin/env python3
"""Download CP/M-68K software and make boot disks to try it with.

    tools/getsoft.py [DISK ...]

Fetches programs for CP/M-68K from the internet, fixes what does not run on
this system, and writes 800K disk images to build/soft, each with CP/M on
its boot tracks, so any of them starts the Mac.  With no arguments it makes
them all; name disks to make only those.  The disks:

  software    EhBASIC, MicroEMACS, Kermit, COM (runs CP/M-80 .COM programs
              on an 8080 emulator), ERAQ and COMP
  c           DRI's Alcyon C compiler, assembler and linker, the C library
              and headers, HELLO.C and C.SUB.  Also the disk to have in
              A: for the SVS compilers, which link with its LO68
  cbasic      DRI's CBASIC compiler CB68, with LINK68
  pascalmt    DRI's Pascal/MT+, with LINK68
  fortran     SVS FORTRAN-77, for drive B with the c disk in A
  svspascal   SVS Pascal, for drive B with the c disk in A

Each disk has a README.TXT saying how to use what is on it.  Nothing that
is downloaded goes in this repository: the files are kept in
build/soft/cache, and every download is checked against the SHA-256 it had
when this script was written, so a file that has changed is never put on a
disk.  The DRI programs that come with the CP/M-68K distribution (the C
compiler, LO68, LINK68) are taken from third_party/dist, and EhBASIC
from third_party/ehbasic.

What had to change to run here, as the Mac's TPA starts above the ROM's
low memory and the screen has 24 lines:
  - EhBASIC (Atari ST port): built relocatable from its source in
    third_party/ehbasic, changed by tools/ehbasic.py.
  - MicroEMACS (Atari ST port): two bytes patched in the program.
  - COM and Kermit (Amiga port): the relocatable builds, not the ones made
    to load at $500.

Needs Docker, as the build does: the disks are made with cpmtools and
EhBASIC is assembled with AS68, both in the build container.
"""
import hashlib, io, os, shutil, struct, subprocess, sys, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'soft')
CACHE = os.path.join(OUT, 'cache')
SYS = os.path.join(ROOT, 'build', 'sys')
DIST = os.path.join(ROOT, 'third_party', 'dist')
DISK_BYTES = 819200
DISK_BLOCKS = 366                  # 2K blocks for files on a mac800 disk

Z80 = 'http://www.cpm.z80.de/download/'
AMIGA = ('https://raw.githubusercontent.com/juollila/cpm68k-amiga/'
         'e68dfbd4f200528237a777c2fa64e95f41c9da5e/amiga/extras/')
ATARI = ('https://raw.githubusercontent.com/teiram/atari-st-cpm/'
         'ec4c0e27d1c3c17e89e8b52daaa9e429efff7428/ports/')

# name in the cache: (URL, SHA-256)
SOURCES = {
    'cb68.zip': (Z80 + 'cb68.zip',
        'e829abee906627db48a3e005d35ddedc593813c0f669f6b469c6ba45c58a1cfa'),
    'eraq68.zip': (Z80 + 'eraq68.zip',
        'e569aa258002037d3892b12ccca22505636e17caac17be0bc141a376b99abdf8'),
    'comp68k.zip': (Z80 + 'comp68k.zip',
        '21de784a69a3712d8a1d4b69e23f7f10a8f79537248abdcfd5d8c3391d2f4a36'),
    'mtplus68.zip': (Z80 + 'mtplus68.zip',
        '887494730a561e2ed163fbab591f790e1e540838528a69265dadd141839bb7e6'),
    'svsftn.zip': (Z80 + 'fortran77/SVS-FORTRAN-77-PATCHED-TO-WORK.zip',
        'be6ba3390e808ee5d410b37abdff320a4e225d00cadcb619a22eb4f91df73f14'),
    'svspas.zip': (Z80 + 'pascal/SVSPAS21-PATCHED-TO-WORK.zip',
        '96a8e06a7e80e591fcb85beb22cf72d73b7b922137c5bc5cdd7c44f3529328ba'),
    'com.rel': (AMIGA + 'com/com.rel',
        'a94aa0461662f85bf17f637d9d1dfb5784d725e03231555cdebb64b0a7cb9997'),
    'kermit.rel': (AMIGA + 'kermit/kermit.rel',
        '60c0ebe15a5173f3f4479afab5cbc5b3b216a139765084663457b71777ddd2ea'),
    'kermit.txt': (AMIGA + 'kermit/kermit.txt',
        'b432f452f6ca19a4b3a9e1c7d12f61d9c8661d6e6bcafeb08d81c283901d7cb8'),
    'em.rel': (ATARI + 'uemacs/em.rel',
        '81a2272e3a6b843e851af0db44df385fc4c0b57f03fa5f6c7422486667468353'),
    'emacs.hlp': (ATARI + 'uemacs/emacs.hlp',
        '01f64ea97f70f6a60c387b9e2c26ca6dadc67783055f8eaa7e37fecd5994d1aa'),
}

CREDITS = '''Where these came from, with thanks to the people who made them
available:
  www.cpm.z80.de, The Unofficial CP/M Web Site: CB68, Pascal/MT+, the SVS
    compilers (patched to work by Martin, made available by Mogens Bramm),
    ERAQ and COMP
  github.com/teiram/atari-st-cpm (Apache-2.0): the CP/M-68K ports of
    EhBASIC, Lee Davison's Enhanced BASIC, and of MicroEMACS 3.6
  github.com/juollila/cpm68k-amiga: the CP/M-68K builds of COM and Kermit
'''


def fetch(name):
    url, want = SOURCES[name]
    path = os.path.join(CACHE, name)
    if not os.path.exists(path) or sha256(open(path, 'rb').read()) != want:
        print('download ' + url)
        req = urllib.request.Request(url, headers={'User-Agent': 'getsoft'})
        data = urllib.request.urlopen(req, timeout=60).read()
        if sha256(data) != want:
            sys.exit('%s is not the file this script knows (SHA-256 %s): not used'
                     % (url, sha256(data)))
        os.makedirs(CACHE, exist_ok=True)
        open(path, 'wb').write(data)
    return open(path, 'rb').read()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def member(zipname, name):
    """A file out of a downloaded zip, found by its name in any case"""
    z = zipfile.ZipFile(io.BytesIO(fetch(zipname)))
    for n in z.namelist():
        if n.lower() == name.lower():
            return z.read(n)
    sys.exit('%s has no %s' % (zipname, name))


def dist(name):
    return open(os.path.join(DIST, name), 'rb').read()


def text(s):
    """A text file as CP/M wants it: CR LF, and ^Z at the end"""
    return s.replace('\n', '\r\n').encode('latin-1') + b'\x1a'


def header(prog):
    return struct.unpack('>HIIIIIIH', prog[:28])


def patch(data, offset, old, new, what):
    if data[offset:offset + len(old)] != old:
        sys.exit('cannot patch %s: the bytes are not the expected ones' % what)
    return data[:offset] + new + data[offset + len(old):]


# --- the programs that need work ---------------------------------------

def ehbasic():
    """EhBASIC from third_party/ehbasic, which the boot disk takes too
    with make BASIC=1: changed by tools/ehbasic.py to run here, then
    assembled with AS68 and LO68 as a relocatable program"""
    work = os.path.join(OUT, 'work', 'ehbasic')
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    for f in ('AS68.68K', 'AS68SYMB.DAT', 'LO68.68K'):
        shutil.copy(os.path.join(SYS, f), work)
    subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'ehbasic.py'),
                    os.path.join(ROOT, 'third_party', 'ehbasic', 'ehbasic.s'),
                    os.path.join(work, 'EHBASIC.S')], check=True)
    container(work, ['sh', '-c', 'm68 AS68.68K -u EHBASIC.S > AS.LOG 2>&1; '
                     'm68 LO68.68K -r -o EHBASIC.68K EHBASIC.O'])
    path = os.path.join(work, 'EHBASIC.68K')
    if not os.path.exists(path):
        sys.exit('EhBASIC did not assemble: see ' + os.path.join(work, 'AS.LOG'))
    return open(path, 'rb').read()


def microemacs():
    """The Atari ST MicroEMACS 3.6, VT52.  Two patches:
    - its bios() helper loads the parameter with MOVE.W 6(SP),D1, the high
      word of the long ttputc() passes, so every character went out as a
      NUL: MOVE.L instead.  The other callers, CONIN and CONST, pass none.
    - it was built for 25 lines (term.t_nrow 24): 24 lines here."""
    prog = fetch('em.rel')
    magic, tlen, dlen = header(prog)[:3]
    bios, term = 0x81ec, 0xc834          # _bios and _term, from its symbols
    prog = patch(prog, 28 + bios, bytes.fromhex('302f0004322f0006'),
                 bytes.fromhex('302f0004222f0006'), 'MicroEMACS bios()')
    prog = patch(prog, 28 + term, bytes.fromhex('00180050'),
                 bytes.fromhex('00170050'), 'MicroEMACS screen size')
    return prog


def hello_com():
    """A CP/M-80 program for COM: MVI C,9; LXI D,msg; CALL 5; RET"""
    code = bytes([0x0e, 0x09, 0x11, 0x09, 0x01, 0xcd, 0x05, 0x00, 0xc9])
    code += b'Hello from the 8080, emulated by COM\r\n$'
    return code + b'\x1a' * (128 - len(code))


# --- the disks -------------------------------------------------------

def disk_software():
    readme = '''SOFTWARE: programs for CP/M-68K

EHBASIC     Lee Davison's Enhanced BASIC 3.52 for the 68000.  Type EHBASIC,
            then BASIC lines.  ^C stops a program.  It is all upper case:
            PRINT, RUN, LIST, NEW.  SAVE and LOAD ask for a file name, of
            up to 8 letters, and keep the program in NAME.BAS.  ^Z goes
            back to CP/M.
EM          MicroEMACS 3.6, a screen editor.  EM FILE.TXT edits a file.
            ^X^S saves, ^X^C leaves, ^X^F reads another file.  The Command
            key works as Control.  EMACS.HLP lists the commands.
KERMIT      Kermit file transfer over the modem port (9600 baud):
            KERMIT R receives a file, KERMIT S FILE sends one.  KERMIT.TXT
            has the settings for C-Kermit on the other computer.
COM         Runs CP/M-80 programs on an 8080 emulator: COM HELLO runs
            HELLO.COM.  The 8080 only, no Z80 instructions.
ERAQ        Erases files, asking for each: ERAQ *.BAK
COMP        Compares two files: COMP A.TXT B.TXT

''' + CREDITS
    return {
        'EHBASIC.68K': ehbasic(),
        'EM.68K': microemacs(),
        'EMACS.HLP': fetch('emacs.hlp'),
        'KERMIT.68K': fetch('kermit.rel'),
        'KERMIT.TXT': fetch('kermit.txt'),
        'COM.68K': fetch('com.rel'),
        'HELLO.COM': hello_com(),
        'ERAQ.68K': member('eraq68.zip', 'ERAQ68.REL'),
        'ERAQ.DOC': member('eraq68.zip', 'ERAQ68.DOC'),
        'COMP.68K': member('comp68k.zip', 'comp68.rel'),
        'COMP.DOC': member('comp68k.zip', 'comp68.doc'),
        'README.TXT': text(readme),
    }


C_TOOLS = ['DISK4/CP68.REL', 'DISK5/C068.REL', 'DISK5/C168.REL',
           'DISK2/AS68.REL', 'DISK3/LO68.REL', 'DISK1/PIP.REL']
C_HEADERS = ['ASSERT.H', 'CTYPE.H', 'ERRNO.H', 'OPTION.H', 'OSATTR.H',
             'OSIFERR.H', 'OSIF.H', 'PORTAB.H', 'SETJMP.H', 'SIGNAL.H',
             'STDIO.H']


# the machine the examples say hello from: tools/mksoft.py --lisa makes it
# the Lisa 2
MACHINE = 'Macintosh Plus'


def disk_c():
    files = {}
    for t in C_TOOLS:
        files[os.path.basename(t)[:-4] + '.68K'] = dist(t)
    for h in C_HEADERS:
        files[h] = open(find_dist(h), 'rb').read()
    files['AS68SYMB.DAT'] = open(os.path.join(SYS, 'AS68SYMB.DAT'), 'rb').read()
    files['CLIB'] = dist('DISK3/CLIB')
    files['S.O'] = dist('DISK3/S.O')
    files['HELLO.C'] = text('''#include <stdio.h>

main()
{
\tint i;

\tprintf("Hello from Alcyon C on the %s\\n");
\tfor (i = 1; i <= 5; i++)
\t\tprintf("%%d squared is %%d\\n", i, i * i);
}
''' % MACHINE)
    files['C.SUB'] = text('''cp68 $1.c $1.i
c068 $1.i $1.1 $1.2 $1.3 -f
era $1.i
c168 $1.1 $1.2 $1.s
era $1.1
era $1.2
as68 -l -u $1.s
era $1.s
lo68 -r -u_nofloat -o $1.68k s.o $1.o clib
era $1.o
''')
    files['CF.SUB'] = files['C.SUB'].replace(
        b'-u_nofloat -o $1.68k s.o $1.o clib', b'-o $1.68k s.o $1.o clib libf.a')
    files['LIBF.A'] = dist('DISK3/LIBF.A')
    files['README.TXT'] = text('''C: DRI's Alcyon C compiler for CP/M-68K

SUBMIT C HELLO compiles HELLO.C into HELLO.68K; then HELLO runs it.
C.SUB has the steps: CP68 (preprocessor), C068 and C168 (compiler),
AS68 (assembler) and LO68 (linker, with S.O, the start-up, and CLIB).
A program with float or double numbers needs SUBMIT CF, which links the
floating point library LIBF.A too.

This disk is also the one for drive A with the SVS FORTRAN or Pascal disk
in drive B: they link with LO68, S.O and CLIB from A:.

The C Programming Guide for CP/M-68K documents the compiler.
''')
    return files


def find_dist(name):
    for d in sorted(os.listdir(DIST)):
        p = os.path.join(DIST, d, name)
        if os.path.exists(p):
            return p
    sys.exit('the distribution has no ' + name)


def disk_cbasic():
    return {
        'CB68.68K': member('cb68.zip', 'CB68.REL'),
        'CB68.L68': member('cb68.zip', 'CB68.L68'),
        'CB68.DOC': member('cb68.zip', 'CB68.DOC'),
        'LINK68.68K': dist('DISK6/LINK68.REL'),
        'HELLO.BAS': text('''PRINT "Hello from CBASIC on the %s"
FOR I%% = 1 TO 5
    PRINT I%%, I%% * I%%
NEXT I%%
END
''' % MACHINE),
        'CB.SUB': text('''cb68 $1
link68 $1,cb68.l68
era $1.o
'''),
        'README.TXT': text('''CBASIC: DRI's CBASIC compiler CB68 for CP/M-68K

SUBMIT CB HELLO compiles HELLO.BAS into HELLO.68K, then HELLO runs it.
CB.SUB has the two steps: CB68 compiles, LINK68 links with the run-time
library CB68.L68.  CB68.DOC has the release notes.

''' + CREDITS),
    }


def disk_pascalmt():
    names = ['MT68.68K', 'MT68.000', 'PASLIB.L68', 'FPREALS.L68',
             'FULLHEAP.O', 'FIBDEF.LIB', 'MTERRS.TXT', 'READ.ME', 'TEST1.PAS',
             'DIS68.68K']
    files = {n: member('mtplus68.zip', n) for n in names}
    files['LINK68.68K'] = dist('DISK6/LINK68.REL')
    files['MT.SUB'] = text('''mt68 $1
link68 $1,paslib.l68
era $1.o
''')
    files['README.TXT'] = text('''PASCALMT: DRI's Pascal/MT+ 3.3 for CP/M-68K

SUBMIT MT TEST1 compiles TEST1.PAS into TEST1.68K, then TEST1 runs it.
MT.SUB has the two steps: MT68 compiles (MT68.000 is its overlay),
LINK68 links with the run-time library PASLIB.L68.  A program with real
numbers links FPREALS.L68 too.  READ.ME has the release notes.

''' + CREDITS)
    return files


def svs(zipname, compiler, source, example, extra):
    """An SVS compiler, for drive B with the c disk in drive A"""
    files = {
        compiler.upper() + '.68K': member(zipname, compiler + '.rel'),
        'CODE.68K': member(zipname, 'code.rel'),
        'ULINKER.68K': member(zipname, 'ulinker.rel'),
        'FTNLIB.OBJ': member(zipname, 'ftnlib.obj'),
        'PASLIB.OBJ': member(zipname, 'paslib.obj'),
        example.upper(): member(zipname, example),
    }
    for e in extra:
        files[e.upper()] = member(zipname, e)
    return files


def svs_sub(compiler, ext):
    return text('''%s $1.%s
code $1.i
ulinker -l $1.o $1.obj ftnlib.obj paslib.obj
era $1.obj
a:lo68 -r -o $1.68k a:s.o $1.o a:clib
era $1.o
''' % (compiler, ext))


SVS_README = '''%s

This disk goes in drive B, with the C disk in drive A: the compiled
program is linked with LO68, S.O and CLIB from A:.  Boot from the C disk,
then:

    B:
    SUBMIT %s %s

compiles %s into %s, and %s runs it.  %s.SUB has the steps:
%s compiles, CODE generates the code, ULINKER links the SVS
libraries, and LO68 makes the program.  LO68 reports __optoff as an
undefined symbol: a C library module refers to it, and the program runs
all the same.  The manual is on www.cpm.z80.de.

''' + CREDITS


def disk_fortran():
    files = svs('svsftn.zip', 'fortran', 'for', 'EXAMPLE.FOR',
                ['FTNCTERR.SRC', 'FTNRTERR.SRC'])
    files['F.SUB'] = svs_sub('fortran', 'for')
    files['README.TXT'] = text(SVS_README % (
        'FORTRAN: SVS FORTRAN-77 for CP/M-68K', 'F', 'EXAMPLE',
        'EXAMPLE.FOR', 'EXAMPLE.68K', 'EXAMPLE', 'F', 'FORTRAN'))
    return files


def disk_svspascal():
    files = svs('svspas.zip', 'pascal', 'pas', 'example.pas',
                ['ftncterr.src', 'ftnrterr.src', 'pascterr.src'])
    files['P.SUB'] = svs_sub('pascal', 'pas')
    files['README.TXT'] = text(SVS_README % (
        'SVSPASCAL: SVS Pascal 2.1 for CP/M-68K', 'P', 'EXAMPLE',
        'EXAMPLE.PAS', 'EXAMPLE.68K', 'EXAMPLE', 'P', 'PASCAL'))
    return files


DISKS = {
    'software': disk_software,
    'c': disk_c,
    'cbasic': disk_cbasic,
    'pascalmt': disk_pascalmt,
    'fortran': disk_fortran,
    'svspascal': disk_svspascal,
}


# --- making them -----------------------------------------------------

def container(cwd, argv):
    """Runs a command in the build container, in a directory under ROOT,
    or right here when this already runs in it (tools/mksoft.py does)"""
    if shutil.which('cpmcp') and shutil.which('m68'):
        subprocess.run(argv, check=True, cwd=cwd)
        return
    uid = '%d:%d' % (os.getuid(), os.getgid())
    subprocess.run(['docker', 'run', '--rm', '-u', uid, '-v', ROOT + ':/work',
                    '-w', '/work/' + os.path.relpath(cwd, ROOT),
                    'cpm68mac-tools'] + argv, check=True)


def make_disk(name, files):
    blocks = sum((len(d) + 2047) // 2048 for d in files.values())
    if blocks > DISK_BLOCKS:
        sys.exit('%s does not fit: %d blocks of %d' % (name, blocks, DISK_BLOCKS))
    stage = os.path.join(OUT, 'work', name)
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    for n, d in files.items():
        open(os.path.join(stage, n), 'wb').write(d)
    image = os.path.join(OUT, name + '.dsk')
    if os.path.exists(image):
        os.remove(image)
    tools = os.path.join(ROOT, 'tools')
    rel = lambda p: os.path.relpath(p, tools)
    container(tools, ['mkfs.cpm', '-f', 'mac800', '-b',
                      rel(os.path.join(SYS, 'BOOTTRK.BIN')), rel(image)])
    container(tools, ['cpmcp', '-f', 'mac800', rel(image)] +
              [rel(os.path.join(stage, n)) for n in sorted(files)] + ['0:'])
    with open(image, 'r+b') as f:
        f.truncate(DISK_BYTES)
    print('%-10s %s: %d files, %dK free' % (name, os.path.relpath(image, ROOT),
          len(files), (DISK_BLOCKS - blocks) * 2))


def main():
    names = sys.argv[1:] or list(DISKS)
    for n in names:
        if n not in DISKS:
            sys.exit('no disk %s: the disks are %s' % (n, ', '.join(DISKS)))
    # only what the disks need: the boot tracks and the DRI tools, not the
    # boot disk, which make builds with its own choices (BASIC=1)
    subprocess.run([os.path.join(ROOT, 'dmake'), 'build/sys/BOOTTRK.BIN',
                    'build/sys/.tools'], check=True, stdout=subprocess.DEVNULL)
    os.makedirs(OUT, exist_ok=True)
    for n in names:
        make_disk(n, DISKS[n]())


if __name__ == '__main__':
    main()
