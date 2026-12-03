# CP/M-68K for the Macintosh Plus

Digital Research's CP/M-68K 1.3 running on a Macintosh Plus, booting from
an 800K floppy. 

BDOS and CPP are the same as in the original distribution with a new BIOS
that relies on the Mac ROM for the disk and keyboard, and draws the console
directly into the screen memory.

Use of AI: most of the code has been written by Opus 5.5 under Claude Code.

## How does it work

CP/M-68K is split in three parts: the CCP (the command line), the BDOS (the
file system and the system calls) and the BIOS (everything that touches
the hardware). The CCP and BDOS come compiled in DRI's `CPMLIB`, and they
are used unchanged. This project writes the BIOS and the boot code, and
links them with `CPMLIB` into a single `CPM.SYS`, relocated with DRI's RELOC
to `$E8000`, just under the top of a 1MB Plus.

The Mac ROM is not replaced: CP/M runs on top of it. The ROM keeps its
interrupt handlers, its low-memory globals and its system heap, and the
BIOS calls ROM traps for the floppy drives and the keyboard. Everything
else (the console, the serial ports, the disk cache) is new code.

### Booting

1. When the Mac starts, the ROM reads the first two blocks of the floppy
   (the boot blocks) and, if their version byte is `$44`, jumps into them
   before mounting any volume. [src/boot/boot.s](src/boot/boot.s) is that
   code: it asks the ROM's `.Sony` driver to read `CPM.SYS` from the boot
   tracks to `$E8000`, clears its bss, and jumps to it. It never returns to
   the ROM, so the Finder and the System file are never loaded.
2. `CPMLIB`'s entry point calls `_init` in
   [src/bios/biosa.s](src/bios/biosa.s). It installs the BIOS on `TRAP #3`,
   hooks the ROM keyboard driver, and calls `biosinit` in
   [src/bios/bios.c](src/bios/bios.c).
3. `biosinit` does the work the ROM would have done after the boot blocks
   returned: it starts the Event Manager (`_InitEvents`), sets up the
   serial ports, clears the screen and gives CP/M its memory: the TPA,
   from the top of the Mac system heap up to CP/M.
4. Then the CCP starts and shows `A>`, or `C>` when CP/M started from a
   SCSI disk (see below).

[tools/mkdisk.py](tools/mkdisk.py) builds the boot tracks: the 1K of boot
blocks, with the address and size of `CPM.SYS` patched in, followed by
`CPM.SYS` itself.

CP/M can also start from a SCSI disk, with no floppy, when the disk was
made bootable (`tools/cpmhd.py new --boot`, as `cpm68k.hda` and
`cpm68ksoft.hda` are). The ROM starts a SCSI disk in two steps. First it
reads block 0, the driver descriptor map, loads the driver named there and
calls it. That driver puts a drive in the drive queue, and the ROM then
reads and runs that drive's boot blocks, as it does with a floppy. Apple's
driver can't go on the disk, so the disk carries one of its own,
[src/hdboot/hdboot.s](src/hdboot/hdboot.s), in an `Apple_Driver`
partition. Its drive is a 64K `CPMBOOT` partition holding the same boot
area as the floppy: the boot blocks, then `CPM.SYS`. `boot.s` reads
`CPM.SYS` through whichever driver the ROM booted with, so the same boot
blocks serve both. The driver only reads, and CP/M doesn't use it: once
running, the BIOS reads its partitions with the SCSI Manager. A floppy in
the drive still starts first, a System floppy included. Started from a
SCSI disk, CP/M begins on the first drive of that disk instead of A:.

A warm boot (^C, or a program ending) does not read the disk again: CP/M
stays in memory, so the BIOS only writes back the disk cache and restarts
the CCP.

### The BIOS functions

The BIOS is mostly C ([src/bios/bios.c](src/bios/bios.c)), compiled with
Alcyon C. The assembly part ([src/bios/biosa.s](src/bios/biosa.s)) holds
the `TRAP #3` entry, the stubs that call the ROM traps, and the serial port
driver. `cbios` at the end of `bios.c` dispatches every BIOS function:

- **Console output** (CONOUT) is new code. The screen is drawn directly in
  the Mac's frame buffer, 80x24 cells of 6x13 or 6x11 pixels (with Monaco),
  centred on the 512x342 screen. The BIOS understands a subset of the VT52
  escapes, and the Heath H19's additions to them. The font is a table assembled into the BIOS:
  [src/bios/font.s](src/bios/font.s), made from the X11 font by
  [tools/mkfont.py](tools/mkfont.py), or from Monaco by
  [tools/mkmacfont.py](tools/mkmacfont.py).
- **Console input** (CONST, CONIN) uses the ROM. The ROM's keyboard driver
  and the Event Manager queue the key presses, and the BIOS reads them with
  `_GetOSEvent`. It does not use the ROM's translation to characters
  (which lives in the System file): it takes the raw key code and the
  modifiers from the event, and looks them up in its own layout table,
  with dead keys for accents. [tools/mkkeys.py](tools/mkkeys.py) makes the
  layout tables.
- **Disks** (SELDSK, SETTRK, SETSEC, SETDMA, READ, WRITE, FLUSH) use the
  ROM's `.Sony` driver through the `_Read` and `_Write` traps. CP/M asks for
  128-byte sectors, so the BIOS keeps a cache of four 8K tracks, reads whole
  tracks and writes back only the 512-byte blocks that changed. Directory
  writes go to the disk at once; the rest go when the track leaves the
  cache, on FLUSH, or on a warm boot.
- **SCSI disks** go through the ROM's SCSI Manager (`_SCSIDispatch`), with
  plain READ and WRITE commands: when CP/M starts from a floppy, no SCSI
  driver has been loaded to use, and the one a bootable CP/M disk carries
  only reads its boot area. The same track cache sits in front.
- **Serial ports** (LIST, PUNCH, READER, LISTST) are new code. The ROM's
  serial drivers are in the System file, so the BIOS programs the Z8530
  SCC itself and polls it: the printer port for LIST, the modem port for
  PUNCH and READER.
- **Memory and exceptions** (GMRTA, SETXVECT) are new code. SETXVECT refuses
  to change the vectors the ROM needs: the A-line trap and the interrupt
  autovectors.
- **Functions 50 to 54** are new and not part of CP/M. They are numbered
  apart from DRI's 0 to 22, so it is clear which are ours. Programs call
  them with BDOS 50, the direct BIOS call:
  - 50 gives `SETUP` the address of the settings in memory.
  - 51 ejects the disk in a drive (D1: 0 for A:, 1 for B:), after writing
    back what the disk cache holds of it. It returns 0 or the Mac error.
  - 52 tells whether there is a disk in a drive (1 or 0), from the
    driver's drive status, without reading the disk.
  - 53 and 54 read and write a 128-byte sector of the boot area (D1: the
    sector, D2: the buffer) when CP/M started from a SCSI disk, which is
    where `SETUP` saves the settings then. They return 0, 1 on a disk
    error, or -1 when CP/M started from a floppy, whose boot area is the
    first tracks of A:.

### The disk format

Disks are 800K double-sided Mac floppies, which the `.Sony` driver reads
as 1600 blocks of 512 bytes. The BIOS presents them to CP/M as 100 tracks
of 8K, each of 64 sectors of 128 bytes, with no sector skew: the driver
already deals with the physical layout. The disk parameters are in
`dpb800` in [src/bios/bios.c](src/bios/bios.c): 2K allocation blocks and
128 directory entries.

The first 8 tracks (64K) are reserved: the Mac boot blocks and `CPM.SYS`.
The rest is a normal CP/M file system. [tools/diskdefs](tools/diskdefs)
describes the same format to cpmtools, which the build uses to make the
disk image and copy the programs onto it.

On SCSI disks, CP/M lives in partitions of type `CPM68K` in the disk's
Apple partition map, so it can share a disk with a Mac volume. At the cold
boot the BIOS asks every SCSI ID but the Mac's own (7) whether it is a disk,
reads its partition map, and makes every `CPM68K` partition a drive: C:, D:
and on, in the order of the IDs and of the map, up to H:. Nothing else on
the bus gets a letter. The boot screen lists what it found, a line per
drive: the SCSI ID and, after a colon, which CP/M partition of that disk
it is (1 for the first), the size, and the partition's name when it has
one of its own, for example `C: SCSI 0:1, 16M, SYSTEM`. The size of
the partition sets its format: 4K blocks up to 16M, 8K up to 32M, 16K up to
64M (a bigger partition has only its first 64M used), with 1024 directory
entries, no reserved tracks and no directory checksums.
[tools/cpmhd.py](tools/cpmhd.py) makes such partitions and copies files
into them.

### Settings

The keyboard layout and the background colour are kept inside `CPM.SYS`,
in a block of data generated by [tools/mkkeys.py](tools/mkkeys.py). `SETUP`
([src/setup/setup.c](src/setup/setup.c)) changes them in memory, so they
take effect at once, and to save them it writes that block back into the
copy of `CPM.SYS` on the boot tracks of drive A, through the BIOS. When
CP/M started from a SCSI disk, it writes the copy in that disk's `CPMBOOT`
partition instead, with BIOS functions 53 and 54.

### The build

Everything is built with DRI's own tools, the same ones that built CP/M-68K
in the 1980s. They are CP/M-68K programs, so the [Makefile](Makefile) runs
them on Linux under the m68 emulator, in a Docker container
([docker/Dockerfile](docker/Dockerfile)). Alcyon C compiles the C files,
AS68 assembles, LO68 links with `CPMLIB` and the C library, and RELOC fixes
`CPM.SYS` at its address.

The programs added to the disk are built the same way:

- MicroEMACS from its CP/M-68K sources, set for the VT52 console by
  [tools/microemacs.py](tools/microemacs.py).
- TE, written for a Z80 compiler, adapted to Alcyon C by
  [tools/te.py](tools/te.py) and to this console by
  [src/te/te_mac.c](src/te/te_mac.c).
- EhBASIC, patched by [tools/ehbasic.py](tools/ehbasic.py) to load
  anywhere in memory and to read the keyboard without echo.

The same tools run on the Mac itself: the self-hosting test builds
`CPM.SYS` under CP/M and checks it is identical.



## Building

You need Docker. Everything else (make, Python, cpmtools and m68) is in
the build container, which `./dmake` builds the first time it runs and
then runs `make` in.

```
./dmake
```

This writes `cpm68k.dsk`, a raw 800K disk image (819200 bytes). Write it
to a floppy for a real Mac, or put it in an emulator's internal drive.

Options, given on the command line, as `./dmake NAME=value`:

- `LAYOUT`: the keyboard layout at boot, `US` (the default), `UK`, `DE`,
  `FR` or `ES`.
- `VIDEO`: the background at boot, `WHITE` (the default) or `BLACK`.
- `FONT`: the console font, `src/bios/font.s` by default (see below).
- `BASIC`: `1` puts EhBASIC on the disk; the default is `0`. EhBASIC is for
  personal use only: see its license.

For example:

```
./dmake LAYOUT=ES BASIC=1
```

`LAYOUT` and `VIDEO` only set what the disk starts with: `SETUP` changes
both on the running system and can save them to the disk.

Changing an option rebuilds whatever it affects, so there is no need to
clean first. `./dmake clean` removes everything that was built.

### Using the Monaco font

The default console font is the public-domain X11 misc-fixed 6x13. Monaco 9
looks more like a Mac, but it is Apple's, so it is not part of this project.
Take it from a System disk or System file you own:

```
python3 tools/mkmacfont.py SYSTEM.DSK build/monaco.s
./dmake FONT=build/monaco.s
```

`SYSTEM.DSK` can be a 400K or 800K disk image holding a System file, a
System resource fork, or a MacBinary file. See `tools/mkmacfont.py`.

### A hard disk for a BlueSCSI

Without a way to write a floppy from a PC, the Mac can make its own CP/M
floppy. `./dmake hddiskmaker` builds `cpm68kdiskmaker.hda`, a 20MB hard
disk image for a BlueSCSI or another SCSI disk emulator. It starts the Mac
in System 6.0.8, and has CP/M Disk Maker on it: a small Mac application
that writes the CP/M boot disk on a floppy.

1. Copy `cpm68kdiskmaker.hda` to the BlueSCSI's SD card, named for the
   SCSI ID it should have, for example `HD00_512.hda`.
2. Start the Mac from it and open CP/M Disk Maker, on the CP/M Maker disk.
3. Insert an 800K floppy (everything on it is erased) and press Return. The
   program formats it, writes CP/M, reads it back to check it and ejects
   it.
4. Restart with the floppy in the internal drive.

The CP/M on the hard disk is the `cpm68k.dsk` of the same build, with the
same options (`./dmake hddiskmaker LAYOUT=ES` and so on).

System 6.0.8 and Apple's SCSI driver are not part of this project: the
first `./dmake hddiskmaker` downloads them, from the test images of the izmac
emulator at a fixed commit, checks their SHA-256 and keeps them in
`build/cache`. See `tools/mkhd.py`.

### A CP/M hard disk

`./dmake cpmhd` builds `cpm68k.hda`, a disk with only CP/M on it: two
16M partitions, C: and D: when CP/M runs, the first with the files of the
boot disk. Copy it to the BlueSCSI's SD card as for the disk above, on its
own SCSI ID, for example `HD10_512.hda`. The disk is bootable: with no
floppy in the drive, the Mac starts CP/M from it. Other sizes:
`tools/cpmhd.py new DISK 16 32 ... [--boot build/sys/BOOTTRK.BIN
build/sys/HDBOOT.O]`. cpmtools reads and writes
the partitions too, as `tools/cpmhd.py` does.

### A software disk

`./dmake softhd` builds `cpm68ksoft.hda`, a 72MB disk with six CP/M
partitions full of software from the internet. The repository has only the
script that makes it, [tools/mksoft.py](tools/mksoft.py): the programs are
downloaded into `build/soft/cache` and checked against the SHA-256 they had
when the script was written. Whatever their licenses, they are not part of
this project and go to no one but you. Put it on the SCSI bus as the disk
above. It's bootable too, so the Mac starts CP/M from it with no floppy
(in izmac: `izmac cpm68ksoft.hda`):

- C: SYSTEM. The programs of the boot disk, DRI's other utilities, Kermit and
  COM. DRI's nine distribution disks as they came, in user areas 1 to 9. The
  sources of the BIOS, with the compiler and `MAKE.SUB`, in user area 10:
  `SUBMIT MAKE` there rebuilds `CPM.SYS`, byte for byte the same.
- D: EDITORS. ED, MicroEMACS (ME and EM) and TE.
- E: LANGUAGES. For the 68000, one in each user area: Alcyon C with examples,
  CBASIC, Pascal/MT+, SVS FORTRAN-77, SVS Pascal and EhBASIC.
- F: LANGUAGES-80. CP/M-80 languages under COM: MBASIC, ALGOL-M, C/80 and
  muLISP.
- G: APPLICATIONS. WordStar 3.0, installed for this console, and dBASE II.
- H: GAMES. Zork I, II and III, Enchanter, Adventure, Wumpus, Star Trek,
  Othello and more, and the BASIC games of Creative Computing.

Each drive and user area has a `README.TXT`, which says what is there, and
a `SOURCES.TXT`, which says where each file came from. It gives the site
and archive with the SHA-256 of the download, the authors, the file's path
in the archive or in DRI's distribution, and what was changed, if anything.
mksoft.py makes it from what it actually put on the drive. CP/M looks for
a program only
on the current drive, so `C:STAT` runs STAT from another drive. CP/M-80
programs run under COM, an 8080 emulator. Each has a small program with the
same name that starts it ([src/run80/run80.s](src/run80/run80.s)), so `ZORK1`
runs `COM ZORK1`. COM emulates the 8080 but not the Z80, so Z80 programs
are not included. Some 8080 programs did not run either, and are not on the
disk: JRT Pascal, NEVADA EDIT, F83 Forth (which is linked for low memory),
BASCOM and BDS C.

### Other targets

- `./dmake testdisk` makes `build/tests.dsk`, the system disk with the test
  suite on it, and `build/tests.hda`, a SCSI disk with three CP/M
  partitions.
- `./dmake selfdisks` makes `build/self-a.dsk` and `build/self-b.dsk`, for
  building CP/M under CP/M.
- `tools/getsoft.py` makes disks in `build/soft` with more software
  downloaded from the internet: Kermit, a CP/M-80 emulator, CBASIC,
  Pascal/MT+, SVS FORTRAN-77 and Pascal, and DRI's C compiler (see the
  script). The software disk above has all of them, and more.

## What is supported

**Machine.** A Macintosh Plus with 1MB of memory or more, its 800K
floppy drives, and SCSI disks. CP/M sits at `$E8000`, just under 1MB; the TPA runs from the
top of the Mac system heap up to CP/M, about 900K.

**Disks.** Drives A: and B: are the internal and external 800K floppy
drives: 1600 blocks of 512 bytes, seen as 100 tracks of 64 128-byte
sectors. Tracks 0-7 hold the Mac boot blocks and CP/M, which leaves 732K
for files and 128 directory entries. `tools/diskdefs` describes the format
to cpmtools (`-f mac800`), so you can copy files to and from images with
`cpmcp` and `cpmls`. 400K disks are not supported.

Drives C: to H: are the `CPM68K` partitions on SCSI disks, up to 64M each
(see "The disk format" above). CP/M has no folders: each drive has one
directory, split into user areas 0 to 15 (`USER n`).

**Console.** 80 columns by 24 lines on the 512x342 screen, with the
ISO 8859-1 character set. It understands BS, TAB, CR, LF, FF and ^Z
(clear the screen), and these VT52 escapes:

- ESC A, B, C, D: cursor up, down, right, left.
- ESC H: cursor home.
- ESC I: cursor up, scrolling down on the top line.
- ESC E: clear the screen.
- ESC J: clear to the end of the screen.
- ESC K: clear to the end of the line.
- ESC Y row col: move the cursor (row and column plus 32).

It also understands those the Heath H19 adds to them, so programs installed
for the H19 (or Zenith Z19) work:

- ESC L, M: insert and delete a line.
- ESC l: clear the line. ESC o: clear the line up to the cursor. ESC b:
  clear the screen up to the cursor.
- ESC p, q: reverse video on and off.
- ESC j, k: save the cursor position, and go back to it.
- ESC x, y and a character: modes, ignored.

**Keyboard.** The Plus keyboard with its keypad and arrows, in five layouts:
US, British, German, French and Spanish. The international layouts have
dead keys for accents, and Option gives characters the keycaps lack. Command
works as Control. The Mac has no Esc key: use the
keypad's Clear key or Ctrl+[. The arrows send ^^ (up), ^_ (down), ^] (right)
and BS (left, the same as Backspace).

The Spanish layout is copied from the keycaps of a real Spanish Mac Plus
keyboard, which has the same shape as the US one. Shift on the number row
gives `¡ ¿ # $ % / & * ( )`. The keys right of `0` are `- _` and `= +`, and
right of `P` are `´ º` (´ is a dead key) and `[ {`. `Ñ` and `] }` follow
`L`, the top left key is `Ç`, the bottom row ends `, ?`, `. !`, `; :`, and
`' "` sits beside the space bar. With Option: `\` on 6, `|` on 7, `@` on G,
`~` on Ñ, `<` and `>` on `,` and `.`, `ª` and a dead `¨` on the `´` key, and
dead `` ` `` and `^` on the `[` key. An accent followed by a space, or typed
twice, gives the accent alone.

The British, German and French layouts are unverified. They follow Apple's
ISO layouts from memory, and an ISO keyboard has a key more than the Plus,
beside the left Shift. If the Plus keyboards of those countries were laid
out again on the US shape, as the Spanish one was, these layouts are wrong.

**Serial ports.** Both run at 9600 baud, 8 data bits, no parity and 1 stop
bit. LIST goes to the printer port, with handshake; PUNCH and READER use the
modem port. In PIP the punch is `AXO:` and the reader `AXI:`.

**BIOS.** All CP/M-68K 1.3 BIOS functions, plus functions 50 to 54 of our
own: the settings for `SETUP`, eject, whether a drive has a disk, and the
boot area of a SCSI disk. The
test suite calls every BIOS and BDOS function and checks the results, on
the floppy and on SCSI drives.

**On the boot disk:**

- `SETUP` chooses the keyboard layout and the background, and saves them on
  the disk.
- `EJECT` ejects the disk in the current drive, or `EJECT B:` the one in
  B:. When it is the current drive, it waits for another disk before CP/M
  goes on. Starting the Mac with the mouse button held down also ejects
  the floppies.
- Command-Shift-1 and Command-Shift-2 eject the disk in A: or B: whenever
  a program reads the keyboard, as on the Mac. CP/M is not told: after
  putting in another disk, press ^C at the prompt so that it reads the new
  one. `EJECT` does that by itself.
- `PIP`, `STAT`, `ED`, `DDT`, `DUMP`, `COPY`, `INIT`, `SD`, `RELOC`, `MORE`
  and `FIND` are DRI's utilities, from the CP/M-68K 1.3 distribution.
- `ME` is MicroEMACS, Dave Conroy's Emacs-like editor (keys in `ME.TXT`).
- `TE` is Miguel García's small full-screen editor, with WordStar keys.
- `EHBASIC` is Lee Davison's Enhanced BASIC, only with `BASIC=1`; Ctrl+Z
  quits.

`third_party/microemacs/README.md` and `third_party/te/PROVENANCE.md` list the
editors' keys.

**Self-hosting.** CP/M on the Mac can rebuild itself with DRI's tools, and
the result matches the host build byte for byte (`tests/selfhost.py`).

## Testing

The test suite and the self-hosting build run in the izmac emulator, with
its headless frontend:

```
tests/run.py --izmac PATH/TO/headless
tests/selfhost.py --izmac PATH/TO/headless
tests/maker.py --izmac PATH/TO/headless
tests/softhd.py --izmac PATH/TO/headless [--make]
```

`tests/maker.py` checks CP/M Disk Maker: it writes a blank floppy in izmac
and compares it with `cpm68k.dsk`. It needs the `-insert` option of izmac's
headless frontend. `tests/softhd.py` runs programs from each drive of the
software disk and reads what they write back from the screen. With
`--make`, it also rebuilds CP/M on C: and compares the result.

They also need a Macintosh Plus ROM, which is Apple's and not part of this
project. The first run downloads it and keeps it in
`~/.cache/cpm68mac/macplus.rom`; `--rom PATH` uses another file.

`tests/README.md` explains how they work.

## Layout of the source

- `src/boot`: the Mac boot blocks, which load CP/M with the ROM's disk
  driver.
- `src/bios`: the BIOS, `bios.c` (Alcyon C) and `biosa.s` (AS68), and the
  default font.
- `src/setup`: `SETUP`.
- `src/eject`: `EJECT`.
- `src/run80`: the launcher of the CP/M-80 programs of the software disk.
- `src/hdboot`: the SCSI driver that makes a CP/M disk bootable.
- `src/te`: our adaptation of TE to this console and to Alcyon C.
- `src/maker`: CP/M Disk Maker, the Mac application of the hard disk (AS68).
- `tools`: Python scripts that make the boot tracks, the fonts and the
  keyboard layouts, and prepare the third-party sources.
- `tests`: the test suite and the self-hosting build.
- `third_party`: the DRI distribution, m68, and the programs put on the
  disk, each with a note on where it came from and its license.
- `docker`: the build container.

## Licenses

- This project's own code (the BIOS, boot blocks, `SETUP`, CP/M Disk
  Maker, tools and tests) is under the MIT license: see `LICENSE`.
- CP/M-68K 1.3 (`third_party/dist`) is Digital Research's, used under the
  license DRDOS, Inc. granted in July 2022: see
  `third_party/dist/LICENSE.md`.
- m68 (`third_party/m68`) is under CC0 1.0.
- MicroEMACS (`third_party/microemacs`) is in the public domain.
- TE (`third_party/te`, `src/te`, `tools/te.py`) is under the GPL, version 2
  or later.
- EhBASIC (`third_party/ehbasic`) is free for personal use only and is not
  open source. It is only built with `BASIC=1`.
- The X11 misc-fixed font is in the public domain.

No Apple code or data is part of this project: the Mac ROM, Monaco and the
System file come from what you own, and the System 6.0.8 of the hard disk
image is downloaded when it is built.

## References

**Digital Research**
- *CP/M-68K Operating System System Guide*: the BIOS interface, the disk
  parameter tables, the memory region table and the boot process.
- *CP/M-68K Operating System Programmer's Guide*: the BDOS functions, the
  program file format and its relocation, AS68, LO68 and RELOC.
- *C Language Programming Guide for CP/M-68K*: Alcyon C and its library.
- The CP/M-68K 1.3 distribution and its sources, from The Unofficial CP/M
  Web Site, <http://www.cpm.z80.de/>, which also has the license:
  <http://www.cpm.z80.de/license.html>.

**Apple**
- *Inside Macintosh*, volumes I to IV: the boot blocks, the Device Manager
  and the `.Sony` driver, the Event Manager and the keyboard driver, the
  low-memory globals, the Z8530 serial ports, the format of resource
  forks and `FONT` resources, and the key codes (volume III, figure 9).
- *Inside Macintosh: Text*: keyboard layouts and the international keyboard.

**Other CP/M-68K ports and tools**
- izmac, my Macintosh Plus emulator used for the tests:
  <https://github.com/ivanizag/izmac>.- m68, David Lee's 68000 emulator that runs the DRI tools on Linux:
  <https://github.com/davidly/m68>.
- Ignacio Teira's CP/M-68K for the Atari ST, the source of the EhBASIC port:
  <https://github.com/teiram/atari-st-cpm>.
- Juha Ollila's CP/M-68K for the Amiga, the source of the Kermit and COM
  builds: <https://github.com/juollila/cpm68k-amiga>.
- cpmish, David Given's CP/M distribution, for its copy of the DRI sources:
  <https://github.com/davidgiven/cpmish>.
- cpmtools, which makes and reads the disk images:
  <http://www.moria.de/~michael/cpmtools/>.
- MicroEMACS for CP/M-68K: <http://www.cpm.z80.de/download/me68k.zip>.
- TE: <https://github.com/MiguelVis/te>.
