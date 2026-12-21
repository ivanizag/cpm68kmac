# How it works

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
   before mounting any volume. [src/boot/boot.s](../src/boot/boot.s) is that
   code: it asks the ROM's `.Sony` driver to read `CPM.SYS` from the boot
   tracks to `$E8000`, clears its bss, and jumps to it. It never returns to
   the ROM, so the Finder and the System file are never loaded.
   Before all that it compares the end of CP/M with the start of the screen
   (`ScrnBase`), and with less than 1MB it shows that there is not enough
   memory and stops. Without the check a 512Ke would start: its memory
   repeats every 512K, so `$E8000` is `$68000`, but the TPA would run over
   the low memory of the Mac.
2. `CPMLIB`'s entry point calls `_init` in
   [src/bios/biosa.s](../src/bios/biosa.s). It installs the BIOS on `TRAP #3`,
   hooks the ROM keyboard driver, and calls `biosinit` in
   [src/bios/bios.c](../src/bios/bios.c).
3. `biosinit` does the work the ROM would have done after the boot blocks
   returned: it starts the Event Manager (`_InitEvents`), sets up the
   serial ports, clears the screen and gives CP/M its memory: the TPA,
   from the top of the Mac system heap up to CP/M.
4. Then the CCP starts and shows `A>`, or `C>` when CP/M started from a
   SCSI disk (see "Booting from a SCSI disk" below).

[tools/mkdisk.py](../tools/mkdisk.py) builds the boot tracks: the 1K of boot
blocks, with the address and size of `CPM.SYS` patched in and the message
for a Mac with not enough memory added, with its glyphs, followed by
`CPM.SYS` itself.

### Booting on a Macintosh 128K or 512K

Their 64K ROM also reads the boot blocks and calls them, but it leaves no
driver refnum at `$B34`: `boot.s` tells the ROMs apart by `ROM85` (`$28E`,
negative on the 64K ROM) and reads through the `.Sony` driver, -5, then.
On a 128K, CP/M goes from about `$F900` to `$1A700`, over the place the ROM
loaded the boot blocks (`$10000`) and its stack (`$FC00`): so `boot.s` first
moves the stack below where CP/M goes, copies itself under it and goes on
from the copy.

The 64K ROM has no `_InitEvents` either: its traps share one table, and the
number of `_InitEvents` is a QuickDraw routine there. Apple's boot blocks
of 1984 made the event queue by hand, and the 400K BIOS does the same
(`initev64` in `bios.c`): 30 elements of 22 bytes, all free, `SysEvtBuf`,
`EvtBufCnt`, `SysEvtMask` and the key repeat thresholds from the parameter
RAM.

### Booting from a SCSI disk

CP/M can also start from a SCSI disk, with no floppy, when the disk was
made bootable (`tools/cpmhd.py new --boot`, as `cpm68kmac.hda` and
`cpm68kmac_software.hda` are). The ROM starts a SCSI disk in two steps.
First it reads block 0, the driver descriptor map, loads the driver named
there and calls it. That driver puts a drive in the drive queue, and the ROM then
reads and runs that drive's boot blocks, as it does with a floppy. Apple's
driver can't go on the disk, so the disk carries one of its own,
[src/hdboot/hdboot.s](../src/hdboot/hdboot.s), in an `Apple_Driver`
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

The BIOS is mostly C ([src/bios/bios.c](../src/bios/bios.c)), compiled with
Alcyon C. The assembly part ([src/bios/biosa.s](../src/bios/biosa.s)) holds
the `TRAP #3` entry, the stubs that call the ROM traps, and the serial port
driver. `cbios` at the end of `bios.c` dispatches every BIOS function:

- **Console output** (CONOUT) is new code. The screen is drawn directly in
  the Mac's frame buffer, 80x24 cells of 6x13 or 6x11 pixels (with Monaco),
  centred on the 512x342 screen. The BIOS understands a subset of the VT52
  escapes, and the Heath H19's additions to them. The font is a table
  assembled into the BIOS: [src/bios/font.s](../src/bios/font.s), made from
  the X11 font by [tools/mkfont.py](../tools/mkfont.py), or from Monaco by
  [tools/mkmacfont.py](../tools/mkmacfont.py).
- **Console input** (CONST, CONIN) uses the ROM. The ROM's keyboard driver
  and the Event Manager queue the key presses, and the BIOS reads them with
  `_GetOSEvent`. It does not use the ROM's translation to characters
  (which lives in the System file): it takes the raw key code and the
  modifiers from the event, and looks them up in its own layout table,
  with dead keys for accents. [tools/mkkeys.py](../tools/mkkeys.py) makes the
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
`dpbfl` in [src/bios/bios.c](../src/bios/bios.c): 2K allocation blocks and
128 directory entries. The 400K disk is 50 tracks, 5 of them reserved, with
64 directory entries.

The first 8 tracks (64K) are reserved: the Mac boot blocks and `CPM.SYS`.
The rest is a normal CP/M file system. [tools/diskdefs](../tools/diskdefs)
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
[tools/cpmhd.py](../tools/cpmhd.py) makes such partitions and copies files
into them.

### Settings

The keyboard layout and the background colour are kept inside `CPM.SYS`,
in a block of data generated by [tools/mkkeys.py](../tools/mkkeys.py). `SETUP`
([src/setup/setup.c](../src/setup/setup.c)) changes them in memory, so they
take effect at once, and to save them it writes that block back into the
copy of `CPM.SYS` on the boot tracks of drive A, through the BIOS. When
CP/M started from a SCSI disk, it writes the copy in that disk's `CPMBOOT`
partition instead, with BIOS functions 53 and 54.

### The build

Everything is built with DRI's own tools, the same ones that built CP/M-68K
in the 1980s. They are CP/M-68K programs, so the [Makefile](../Makefile) runs
them on Linux under the m68 emulator, in a Docker container
([docker/Dockerfile](../docker/Dockerfile)). Alcyon C compiles the C files,
AS68 assembles, LO68 links with `CPMLIB` and the C library, and RELOC fixes
`CPM.SYS` at its address.

The programs added to the disk are built the same way:

- MicroEMACS from its CP/M-68K sources, set for the VT52 console by
  [tools/microemacs.py](../tools/microemacs.py).
- TE, written for a Z80 compiler, adapted to Alcyon C by
  [tools/te.py](../tools/te.py) and to this console by
  [src/te/te_mac.c](../src/te/te_mac.c).
- EhBASIC, patched by [tools/ehbasic.py](../tools/ehbasic.py) to load
  anywhere in memory and to read the keyboard without echo.

The same tools run on the Mac itself: the self-hosting test builds
`CPM.SYS` under CP/M and checks it is identical.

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
- `src/lisa`: the Lisa 2's boot block and BIOS (see [the Lisa 2](lisa.md)).
- `tools`: Python scripts that make the boot tracks, the fonts and the
  keyboard layouts, and prepare the third-party sources.
  `tools/keyboards` has Apple's Plus keyboard layouts, taken out of System 6
  by `tools/kchr.py`.
- `tests`: the test suite and the self-hosting build.
- `third_party`: the DRI distribution, m68, and the programs put on the
  disk, each with a note on where it came from and its license.
- `docker`: the build container.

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
  <https://github.com/ivanizag/izmac>.
- m68, David Lee's 68000 emulator that runs the DRI tools on Linux:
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
