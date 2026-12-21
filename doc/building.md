# Building

You need Docker. Everything else (make, Python, cpmtools and m68) is in
the build container, which `./dmake` builds the first time it runs and
then runs `make` in.

```
./dmake
```

This writes `cpm68kmac.dsk`, a raw 800K disk image (819200 bytes). Write it
to a floppy for a real Mac, or put it in an emulator's internal drive.

Options, given on the command line, as `./dmake NAME=value`:

- `LAYOUT`: the keyboard layout at boot, `US` (the default), `UK`, `DE`,
  `FR` or `ES`.
- `VIDEO`: the background at boot, `WHITE` (the default) or `BLACK`.
- `FONT`: the Mac's console font, `src/bios/font.s` by default, or
  `monaco` (see below).
- `LISAFONT`: the Lisa's console font, `mda` by default (see [The Lisa
  2](#the-lisa-2)). The two are apart, so one command can build both
  machines' images, each in its font.
- `VERSION`: what the boot screen shows after "cpm68kmac", `dev` by
  default. The release workflow gives the tag, such as `v1.1`.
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
`./dmake FONT=monaco` takes it from the System 6.0.8 that the hard disk for
a BlueSCSI downloads (see below): the first time, it downloads that into
`build/cache`, and `tools/mkmacfont.py` makes `build/font/monaco.s` from
it. The images of the releases are built this way.

It can also come from a System disk or System file you own:

```
python3 tools/mkmacfont.py SYSTEM.DSK build/monaco.s
./dmake FONT=build/monaco.s
```

`SYSTEM.DSK` can be a 400K or 800K disk image holding a System file, a
System resource fork, or a MacBinary file. See `tools/mkmacfont.py`.

### A hard disk for a BlueSCSI

Without a way to write a floppy from a PC, the Mac can make its own CP/M
floppy. `./dmake hddiskmaker` builds `cpm68kmac_diskmaker.hda`, a 20MB hard
disk image for a BlueSCSI or another SCSI disk emulator. It starts the Mac
in System 6.0.8, and has CP/M Disk Maker on it: a small Mac application
that writes the CP/M boot disk on a floppy.

1. Copy `cpm68kmac_diskmaker.hda` to the BlueSCSI's SD card, named for the
   SCSI ID it should have, for example `HD00_512.hda`.
2. Start the Mac from it and open CP/M Disk Maker, on the CP/M Maker disk.
3. Insert an 800K floppy (everything on it is erased) and press Return. The
   program formats it, writes CP/M, reads it back to check it and ejects
   it.
4. Restart with the floppy in the internal drive.

The CP/M on the hard disk is the `cpm68kmac.dsk` of the same build, with the
same options (`./dmake hddiskmaker LAYOUT=ES` and so on).

System 6.0.8 and Apple's SCSI driver are not part of this project: the
first `./dmake hddiskmaker` downloads them, from the test images of the izmac
emulator at a fixed commit, checks their SHA-256 and keeps them in
`build/cache`. See `tools/mkhd.py`.

### A CP/M hard disk

`./dmake cpmhd` builds `cpm68kmac.hda`, a disk with only CP/M on it: two
16M partitions, C: and D: when CP/M runs, the first with the files of the
boot disk. Copy it to the BlueSCSI's SD card as for the disk above, on its
own SCSI ID, for example `HD10_512.hda`. The disk is bootable: with no
floppy in the drive, the Mac starts CP/M from it. Other sizes:
`tools/cpmhd.py new DISK 16 32 ... [--boot build/sys/BOOTTRK.BIN
build/sys/HDBOOT.O]`. cpmtools reads and writes
the partitions too, as `tools/cpmhd.py` does.

### The software disk

`./dmake softhd` builds `cpm68kmac_software.hda`, a 72MB bootable disk with
six CP/M partitions of software downloaded from the internet: see [The
software disk](software-disk.md).

### The 400K disk

`./dmake disk400` builds `cpm68kmac_400.dsk`, a 400K floppy for the Macintosh
128K and 512K: it is `make SMALL=1 cpm68kmac_400.dsk`, built in `build/sys400`.
`bios.c` is compiled with `-DSMALL`: no SCSI, one track buffer, the 400K
disk format, and the event queue set up by hand on the 64K ROM. CP/M is
relocated to end at `$1A700`, where the screen of a 128K starts, wherever
its size puts its start (`tools/dri.py base`). The options above apply to
it too.

### The Lisa 2

`./dmake lisa` builds `cpm68klisa_floppy.dc42` and
`cpm68klisa_profile.image`, CP/M for the Lisa 2 on a 400K diskette and on a
5MB ProFile, as a Disk Copy 4.2 image and a `.image`: it is
`make LISA=1 cpm68klisa_floppy.dc42 cpm68klisa_profile.image`, built in
`build/lisa`, from the Lisa's own boot block and BIOS in `src/lisa`.
`VERSION` applies to it, and `LAYOUT` has only `US` there. Its font is
`LISAFONT`, not `FONT`: `mda` by default, the IBM MDA font, or `lisa`, the
Lisa's own, which the build downloads (see [the
fonts](lisa.md#building-and-running-it)). The images of the releases use
`lisa`, as the Mac's use Monaco. This builds the Lisa's images in
its own font, and the Mac floppy the software disk takes its programs from in
Monaco:

```
./dmake FONT=monaco LISAFONT=lisa lisa lisasoft
```
`./dmake lisasoft` builds `cpm68klisa_software.image`, the software disk on a
ProFile for the Lisa (see [The software disk](software-disk.md#on-the-lisa-2)).
See [CP/M-68K on the Lisa 2](lisa.md).

### Other targets

- `./dmake testdisk` makes `build/tests.dsk`, the system disk with the test
  suite on it, and `build/tests.hda`, a SCSI disk with three CP/M
  partitions.
- `./dmake selfdisks` makes `build/self-a.dsk` and `build/self-b.dsk`, for
  building CP/M under CP/M.
- `tools/getsoft.py` makes disks in `build/soft` with more software
  downloaded from the internet: Kermit, a CP/M-80 emulator, CBASIC,
  Pascal/MT+, SVS FORTRAN-77 and Pascal, and DRI's C compiler (see the
  script). The [software disk](software-disk.md) has all of them, and more.

## Testing

The test suite and the self-hosting build run in the izmac emulator, with
its headless frontend:

```
tests/run.py --izmac PATH/TO/headless
tests/selfhost.py --izmac PATH/TO/headless
tests/maker.py --izmac PATH/TO/headless
tests/softhd.py --izmac PATH/TO/headless [--make]
tests/disk400.py --izmac PATH/TO/headless
tests/lisa.py --izlisa PATH/TO/izlisa/headless
```

`tests/maker.py` checks CP/M Disk Maker: it writes a blank floppy in izmac
and compares it with `cpm68kmac.dsk`. It needs the `-insert` option of izmac's
headless frontend. `tests/softhd.py` runs programs from each drive of the
software disk and reads what they write back from the screen. With
`--make`, it also rebuilds CP/M on C: and compares the result.
`tests/disk400.py` starts the 400K disk on izmac's 128K, 512K, 512Ke and
Plus, sees that the 800K disk asks for 1MB on the 512Ke, and needs izmac 1.6 or later. `tests/lisa.py` starts the Lisa diskette in the
[izlisa](https://github.com/ivanizag/izlisa) emulator, whose headless
frontend downloads the Lisa boot ROM itself.

They also need a Macintosh Plus ROM, which is Apple's and not part of this
project. The first run downloads it and keeps it in
`~/.cache/cpm68mac/macplus.rom`; `--rom PATH` uses another file.
`tests/disk400.py` also downloads the ROMs of the 128K and the 512K there.

[tests/README.md](../tests/README.md) explains how they work.
