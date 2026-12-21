# Test suite

`TESTS.68K` calls every BIOS and BDOS function of CP/M-68K on the Macintosh
Plus and checks what it gets back. `tests/run.py` runs it in the izmac
emulator and reports.

```
tests/run.py --izmac PATH/TO/headless
```

Or set `IZMAC_HEADLESS` instead of the option. The script
builds `build/tests.dsk` and `build/tests.hda` with `./dmake testdisk`
(skip with `--no-build`), boots the floppy with the hard disk on SCSI ID 0,
types `tests`, and exits with status 0 only if every check passed. The hard
disk has three CP/M partitions, C: 2M, D: 1M and E: 17M, one for each kind
of format the BIOS works out. The run leaves its files in `build/testrun`:
`serial.txt` (every line the program reported), `screen.png` (the screen at
the end), `izmac.log` and the disks as the run left them.

## What you need

- Docker, for `./dmake`, as for any build.
- Python 3.
- izmac's headless frontend, built from the izmac source with
  `go build -o headless ./frontend/headless`. It needs the izmac options
  `-type`, `-modemin` and `-stopon`.
- A Macintosh Plus ROM. It is Apple's and is not part of this project, so
  `tests/macrom.py` downloads it the first time, from the Macintosh ROM
  archive at the Internet Archive (the file izmac fetches itself when it has
  no ROM), checks its SHA-256 and keeps it in
  `~/.cache/cpm68mac/macplus.rom` (under `$XDG_CACHE_HOME` if set). Later runs
  use that copy. To use another file, give `--rom PATH` or set `MACPLUS_ROM`.
  The GitHub workflow keeps the same directory in the Actions cache, so it
  downloads the ROM only when that cache is empty.

## How it works

- **Results go out of the modem port.** The program reports through BIOS PUNCH,
  one `PASS` or `FAIL` line per check. izmac writes what the port sends to a
  file (`-printer raw -printerport modem`), and `-stopon "TESTS FINISHED"` ends
  the run as soon as the program is done.
- **CHECK lines** carry bytes that a BIOS or BDOS punch call sent itself. The
  runner checks that they read `[OK]`.
- **READER input:** the runner sends `R!` into the modem port (`-modemin`) for
  the BIOS 7 and BDOS 3 tests.
- **Keys:** the program posts key events into the Mac event queue with the ROM's
  `_PPostEvent`, the way the keyboard driver does. Each one has a raw key code
  and modifiers, so the console input tests need nobody at the keyboard, and
  they also check the US, Spanish, British, German and French layouts,
  including dead keys.
- **Console output** is checked by reading screen memory from inside the
  program, since the BIOS draws straight to it. The program finds the
  font's size from a block it draws, so the checks work with either font.
- **Three phases**, because some calls end the program:
  1. `TESTS` runs everything that returns, then BDOS 47 chains to `TESTS P2`.
  2. `TESTS P2` puts `TESTS P3` in the event queue and calls BIOS 1, the warm
     boot. The CCP then reads that command.
  3. `TESTS P3` checks BDOS 62 and ends with BDOS 0.

  BIOS 0, the cold boot, is the boot itself.

The disk tests write only scratch files, which they delete, and one spare
sector of the boot tracks, which they put back.

## Building CP/M under CP/M

```
tests/selfhost.py --izmac PATH/TO/headless
```

This builds the system on the emulated Mac with DRI's own tools and checks
that the result matches the host build byte for byte.

- `./dmake selfdisks` makes two disks:
  - `build/self-a.dsk` boots and holds CP68, C068, C168, AS68, LO68, RELOC
    and PIP. They are the distribution's `.REL` files renamed `.68K`, so the
    CCP finds them and relocates them as it loads them.
  - `build/self-b.dsk` holds the BIOS sources, `MAKE.SUB` (from
    `tests/make.sub`), CPMLIB, CLIB and the assembler's symbol file.
- The script boots with A: in the internal drive and B: in the external one.
  It types `B:` and `SUBMIT MAKE` (SUBMIT is built into the CCP).
- The Mac compiles `BIOS.C`, assembles the four modules, links them with
  CPMLIB and relocates the result to `$E8000`, as the Makefile does.
- The last line, `PIP AXO:=SELFDONE.TXT`, sends `SELFHOST DONE` to the
  punch. That tells the script the build has finished. This PIP calls the
  punch `AXO:`, not `PUN:`.
- The script copies `BIOS.O`, `CPM.REL` and `CPM.SYS` off B: and compares
  them with `build/sys`.

It takes about 10 seconds. The files of the run are in `build/selfhost`.

## Notes from writing it

- The Mac ROM traps want supervisor state, and a CP/M program runs in user
  state. The program enters supervisor state with BDOS 62 around each trap.
- A handler set with BDOS 61 must end with RTR. The BDOS calls it only for
  exceptions raised in user state.
- The first read of a disk nobody has mounted must be block 0. Until the
  .Sony driver has read a sector it takes a disk as single sided, so a first
  read further in starts on the wrong track. On a Mac the Finder's mount
  reads first; here the BIOS reads block 0 on the first SELDSK of a drive.
  The self-hosting build found this on drive B.
- The CCP fills the default FCB of a chained command (BDOS 47) but leaves its
  command tail empty. The run reports this as a `NOTE` line.
- A chained command (BDOS 47) also runs in user area 0, whatever area the
  chain came from. RUN80, the launcher of the software disk, loads COM with
  BDOS 59 itself and gives it the base page the CCP would have given it.
  The CCP writes the current drive, counting A: as 1, in the FCBs that have
  no drive. CP/M-68K command tails have no space in front, as CP/M-80 ones
  do.
- Programs that look for their files on A: stop at a disk error when CP/M
  started from a SCSI disk and A: has no floppy. MicroEMACS for the Atari
  ST (EM) did: it searches the current drive, then A:. mksoft.py patches A:
  out of its list.
- AS68 reads `0:as68symb.dat`, from user area 0. In any other area it
  needs `-s d:`.
- AS68 takes the labels `r1` to `r15` for registers, and assembles the
  branches to them without saying so.
- Alcyon C: `*(WORD *)&array[k]` reads one byte. K&R C passes a WORD where
  a LONG parameter is expected without converting it, so every value given
  to `v()` is cast to LONG.

## CP/M Disk Maker

```
tests/maker.py --izmac PATH/TO/headless
```

This checks the Mac application of the hard disk image (`make hddiskmaker`),
which writes the CP/M boot disk on a floppy.

- `./dmake build/maker/TEST.HDA` makes the hard disk of `make hddiskmaker`,
  with CP/M Disk Maker in the System Folder in place of the Finder. The Mac
  starts it by itself, and the test needs no mouse to open it.
- The script boots it, puts a blank 800K floppy in the internal drive with
  izmac's `-insert` option once the program is running, and types Return.
- The program formats the floppy, writes the image, reads it back and
  ejects it. The script then checks that the floppy is `cpm68kmac.dsk` byte
  for byte.

The files of the run are in `build/makerrun`.

## The 400K disk

```
tests/disk400.py --izmac PATH/TO/headless [CASE...]
```

This checks `cpm68kmac_400.dsk` (`make disk400`) on the models of izmac 1.6:
the 128K, the 512K, the 512Ke and the Plus. Each case starts the model from a copy of
the disk, types commands and reads the screen back with
[screen.py](screen.py), as the software disk's test below does. On the 128K
it lists the disk, copies a file with PIP and runs the copy, writes a file
with ED and dumps it, and saves a setting with SETUP and starts again to see
it. Two cases start from the external drive with the internal one empty, as
from a Floppy Emu: the 800K disk on the Plus and the 400K one on the 128K,
which have to make the external drive A: and save the settings there. izmac
keeps a disk with no boot blocks out of the internal drive until the Finder
runs, which it never does here, so an empty image in the internal drive
leaves it empty. On the 512Ke, which has the drive for it but not the
memory, the 800K disk has to say that it needs 1MB. The ROMs of the 128K and the 512K are downloaded and kept
as the Plus's is ([macrom.py](macrom.py)). The cases leave their screens in
`build/disk400run/NAME`.

## The Lisa 2

```
tests/lisa.py --izlisa PATH/TO/headless [CASE...]
```

This checks `cpm68klisa_floppy.dc42` and `cpm68klisa_profile.image`
(`make lisa`) in [izlisa](https://github.com/ivanizag/izlisa), the Lisa 2
emulator, with its headless frontend
(`go build -o headless ./frontend/headless` in izlisa, or set
`IZLISA_HEADLESS`). Each case starts the Lisa from copies of the diskette,
the ProFile or both. The parameter memory is blank, so the boot ROM starts
the ProFile if there is one and the diskette if not; or it names the Sony,
to start the diskette with a ProFile there; or it is zeros, device 0, which
a Lisa 2 takes for the ProFile. It runs an izlisa script (`type=dir|`,
`key=Apple+Z` and frame counts) and reads the screen back with
[screen.py](screen.py), which reads its 9-pixel cells against the font the
diskette was built with (`build/lisa/FONT.S`). The cases:

- from the diskette: list it, copy a program with PIP and run the copy,
  then start again to see it is still there; write a file with ED (Apple-Z
  for Control-Z) and dump it; start with 512K and 2MB to see the TPA follow
  the memory; select B: and C: with no ProFile, select errors;
- from the ProFile: list it, see it is C: and CP/M starts there; copy a
  program with PIP, run it and find it after starting again; read the
  diskette as A:; start from it with a parameter memory of zeros;
- from the diskette with a ProFile there: copy onto C:, the ProFile, run
  the copy from there, and find it after starting again;
- from each: copy a program with PIP, press the power switch (`power`),
  see izlisa say the Lisa is off, and find the copy after starting again;
- EJECT: from the diskette, eject it, see EJECT ask for another, put it
  back (`disk=`) and list it; from the ProFile, eject A:, then C:, which
  is no floppy, then A: again, which is empty; Apple-Shift-1, as the
  welcome message says, and with the keypad's 1: the diskette back in, ^C
  and a listing.

The Lisa boot
ROM is Apple's: izlisa downloads it from Bitsavers the first time, into
`~/.cache/cpm68mac/lisa`. The boot ROM's memory test is slow, so a case takes
some 40 emulated seconds; they run in parallel, in a few seconds, and leave
their screens in `build/lisarun/NAME`.

```
tests/lisasoft.py --izlisa PATH/TO/headless [--make] [CASE...]
```

This checks `cpm68klisa_software.image` (`make lisasoft`) as
[softhd.py](softhd.py) checks the Mac's: each case starts the Lisa from the
software ProFile alone, runs a program on one of its drives, C: to H:, and
reads the screen back. The cases: the drives listed at boot, COM's 8080
hello, ME, the C compiler on a sieve, EhBASIC, MBASIC, WordStar saving a
file, dBASE II, Zork I and a BASIC game. `--make` also runs `SUBMIT MAKE` in
user area 10 of C: and compares the `CPM.SYS` it made with
`build/lisa/CPM.SYS`, reading the partition with cpmtools in the build
container. They leave their screens in `build/lisasoftrun/NAME`.

## The software disk

```
tests/softhd.py --izmac PATH/TO/headless [--make] [CASE...]
```

This checks `cpm68kmac_software.hda` (`make softhd`). Each case starts the
Mac from the software disk alone, with no floppy, which also checks that the
disk is bootable (`src/hdboot`). It then types a command, and reads the
screen back as text with [screen.py](screen.py). screen.py matches each 6x14
cell against the glyphs of `src/bios/font.s`. The case passes if the text it
expects is on the screen. The cases run in parallel, one izmac each, and
leave their screens in `build/softrun/NAME`.

They compile and run a program with each compiler. They also start each
game, and save a file from WordStar and type it back. `--make` also runs
`SUBMIT MAKE` in user area 10 of C:, which takes about five emulated
minutes. It then compares the `CPM.SYS` it made with the build's, reading
the partition with cpmtools in the build container.
