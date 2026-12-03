#!/usr/bin/env python3
"""Make EhBASIC's source run on this CP/M-68K.

    tools/ehbasic.py third_party/ehbasic/ehbasic.s EHBASIC.S

Takes the CP/M-68K source of EhBASIC (third_party/ehbasic, see its README)
and writes it with four changes, for AS68 and LO68 -r to make a
relocatable EHBASIC.68K:

- Memory.  EhBASIC reaches its variables, all in the bss, as label(a3).
  The loader relocates those 16-bit displacements by adding the load
  address, and the 68000 sign-extends them, so a3 has to be the start of
  the bss plus $8000, rounded down to 64K.  The source takes a3 from the
  bottom of the TPA, where the program itself is, and wipes itself out.
  If the bss crosses a $xx8000 line no a3 works for all of it: then it
  says so and goes back to CP/M.
- SAVE and LOAD put the file name in the FCB as it was typed: in upper
  case instead, as CP/M commands can only reach upper case names.
- There is no command to leave: ^Z, read as a key, goes back to CP/M.
- Keys.  It read them with BDOS function 1, which echoes them, and its own
  echo was commented out: so Backspace went back twice, once in the BDOS
  and once in EhBASIC, and the BDOS echoed even keys typed to GET or to
  break a program.  BDOS function 6 instead, which does not echo, and
  EhBASIC's own echo back.

Fails, writing nothing, if the source is not the one these changes fit.
"""
import sys


def crlf(s):
    return s.replace('\n', '\r\n')


START = crlf('''* cpm68mac: EhBASIC reaches its variables, all in the bss, as label(a3).
* The loader relocates those 16-bit displacements by adding the load
* address, and the 68000 sign-extends them: so a3 is the bss start plus
* $8000, rounded down to 64K, which gives each label its own address as
* long as the bss does not cross a $xx8000 line.  The memory runs from
* a3 to the top of the TPA.
    movea.l 4(sp),a1       * the base page
    move.l  $18(a1),d1     * bss start
    add.l   #$8000,d1
    move.l  $18(a1),d2     * bss end
    add.l   $1c(a1),d2
    add.l   #$7fff,d2
    swap    d1
    swap    d2
    cmp.w   d1,d2
    bne     ldbad
    swap    d1
    clr.w   d1
    movea.l d1,a0          * a3, as LAB_COLD will copy it
    move.l  4(a1),d0       * top of the TPA
    sub.l   d1,d0
''')

LOAD_BAD = crlf('''ldbad:
    move.w  #9,d0
    move.l  #ldmsg,d1
    trap    #2
    clr.w   d0
    trap    #2
ldmsg:
    dc.b    'EhBASIC cannot run at this load address$'
    .even
''')

UPPER = crlf('''get_nam2:
    move.b  (a2)+,d0       * cpm68mac: in upper case
    cmpi.b  #'a',d0
    blt.s   get_nam3
    cmpi.b  #'z',d0
    bgt.s   get_nam3
    subi.b  #32,d0
get_nam3:
    move.b  d0,(a1)+
    ''')

CTRL_Z = crlf('''* cpm68mac: ^Z leaves EhBASIC
    cmpi.b  #$1a,d0
    bne.s   notctz
    clr.w   d0
    trap    #2
notctz:
''')

RAW_IN = '\tMOVEQ\t#1,d0\t\t\t\t* get byte form the keyboard'
RAW_IN_NEW = ('\tMOVEQ\t#6,d0\t\t\t\t* cpm68mac: raw input, no echo\r\n'
              '\tMOVE.w\t#$FF,d1')
ECHO = 'LAB_137F\n*\tBSR\t\tLAB_PRNA'
ECHO_NEW = 'LAB_137F\n\tBSR\t\tLAB_PRNA'


def fix(src):
    # the start: from asking the BIOS for the memory table up to the jump
    old = src.index('    move.w  #18,d0  ; Get address of Memory Region Table (MRT)')
    jmp = src.index('    jmp     LAB_COLD')
    after = src.index('\n', jmp) + 1
    src = src[:old] + START + src[jmp:after] + LOAD_BAD + src[after:]

    # the loop that copies the typed name into the FCB
    loop = src.index('get_nam2:')
    end = src.index('dbra', loop)
    src = src[:loop] + UPPER + src[end:]

    # keys without the BDOS's echo, and with EhBASIC's
    for old, new in ((RAW_IN, RAW_IN_NEW), (ECHO, ECHO_NEW)):
        if src.count(old) != 1:
            raise ValueError(old)
        src = src.replace(old, new)

    # after the BDOS call that reads a key
    key = src.index('RETCHR')
    key = src.index('\n', src.index('TRAP', key)) + 1
    return src[:key] + CTRL_Z + src[key:]


def main():
    if len(sys.argv) != 3:
        sys.exit('usage: ehbasic.py SOURCE OUTPUT')
    src = open(sys.argv[1], 'rb').read().decode('latin-1')
    try:
        out = fix(src)
    except ValueError:
        sys.exit('%s is not the EhBASIC source these changes fit' % sys.argv[1])
    open(sys.argv[2], 'wb').write(out.encode('latin-1'))


main()
