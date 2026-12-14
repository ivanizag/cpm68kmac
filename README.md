# CP/M-68K for the Macintosh Plus and the Lisa 2

Digital Research's CP/M-68K 1.3 running on a Macintosh Plus, booting from
an 800K floppy or from a SCSI disk, and on a Macintosh 128K or 512K from a
400K floppy. And on the Apple Lisa 2, from a 400K diskette or a ProFile.

BDOS and CPP are the same as in the original distribution with a new BIOS
that draws the console directly into the screen memory. On the Mac it
relies on the ROM for the disks and the keyboard; on the Lisa it drives the
floppy controller, the ProFile and the keyboard itself.

<img src="doc/images/boot.png" width="512" alt="CP/M-68K started from a floppy on a Macintosh Plus, in the Monaco font, after DIR and STAT">
<img src="doc/images/lisa.png" width="360" alt="CP/M-68K started from a diskette on a Lisa 2, in the IBM MDA font, after DIR and STAT">

Use of AI: most of the code has been written by Opus 5.5 under Claude Code.

## Download

The [releases](https://github.com/ivanizag/cpm68kmac/releases) have the
disk images ready to use:

- `cpm68kmac.dsk`: the CP/M boot floppy, 800K.
- `cpm68kmac_400.dsk`: a 400K boot floppy for the Macintosh 128K and 512K,
  with fewer programs and about 40K of memory for them on a 128K.
- `cpm68kmac.hda`: a bootable hard disk with only CP/M, two 16M drives.
- `cpm68kmac_software.hda`: a bootable hard disk with six drives of software:
  languages, editors, WordStar, dBASE II and games.
- `cpm68kmac_diskmaker.hda`: a hard disk with System 6.0.8 and CP/M Disk Maker,
  to write the CP/M floppy on the Mac itself.

For the Lisa 2, from v1.2 on:

- `cpm68klisa_floppy.dc42`: the CP/M boot diskette, 400K, as Disk Copy 4.2.
- `cpm68klisa_profile.image`: a 5MB ProFile with CP/M and the programs of
  the diskette.
- `cpm68klisa_software.image`: a 10MB ProFile with the six drives of
  software of the Mac's software disk.

The ProFiles are `.image` files, the format of the ProFile emulators of
today: Cameo/Aphid, ArcaneByte's and ESProFile. The diskette goes on a
Floppy Emu. They run on the [izlisa](https://github.com/ivanizag/izlisa)
emulator; they have not been tried on a real Lisa yet.

The hard disks go on a BlueSCSI or another SCSI disk emulator. They all run
on a real Macintosh Plus and on the
[izmac](https://github.com/ivanizag/izmac) emulator, and the 400K floppy on
izmac's 128K and 512K (`izmac -model 128k cpm68kmac_400.dsk`).

## Using it

The activities of izmac go through it step by step, on izmac and on a real
Mac Plus:

- From a floppy: [CP/M-68K on the Macintosh
  Plus](https://github.com/ivanizag/izmac/blob/main/doc/activities/cpm.md)
  starts CP/M from `cpm68kmac.dsk`, looks at the disk, and writes, copies and
  erases a file.
- Making the floppy: [Making the CP/M diskette with CP/M Disk
  Maker](https://github.com/ivanizag/izmac/blob/main/doc/activities/cpm-disk-maker.md)
  writes the CP/M floppy on a blank diskette from `cpm68kmac_diskmaker.hda`,
  for a Mac with no other computer to write it.
- From a hard disk: `cpm68kmac_software.hda` starts CP/M with no floppy in
  the drive. [Writing in
  WordStar](https://github.com/ivanizag/izmac/blob/main/doc/activities/wordstar.md),
  [Programming in C on
  CP/M-68K](https://github.com/ivanizag/izmac/blob/main/doc/activities/alcyon-c.md)
  and [Zork I on
  CP/M](https://github.com/ivanizag/izmac/blob/main/doc/activities/zork.md)
  use it.

`SETUP` chooses the keyboard layout (US, British, German, French or
Spanish) and the background, and saves them on the disk CP/M started from.
The Mac has no Esc key: use the keypad's Clear key or Ctrl+[.

On the Lisa 2, in izlisa:

```
izlisa -pram "" cpm68klisa_floppy.dc42
izlisa -pram "" -profile cpm68klisa_software.image cpm68klisa_floppy.dc42
```

With a ProFile attached the Lisa starts from it: its drives are C: to H:,
and the diskette is A:. The Lisa has no Control and no Esc key: the Apple
key is Control, and Clear or Apple-[ is ESC. The keyboard is US only, and
there is no `SETUP` yet. See [CP/M-68K on the Lisa 2](doc/lisa.md).

## Documentation

- [What is supported](doc/supported.md): the machine, the disks, the
  console and its escapes, the keyboard layouts, the serial ports and the
  programs on the boot disk.
- [The software disk](doc/software-disk.md): what is on each drive of
  `cpm68kmac_software.hda`, and how it is made.
- [Building](doc/building.md): building the images with Docker, the build
  options, the Monaco font, the other targets, and the tests.
- [How it works](doc/how-it-works.md): the boot from a floppy and from a
  SCSI disk, the BIOS, the disk formats, the settings, the build with DRI's
  tools, the layout of the source and the references.
- [CP/M-68K on the Lisa 2](doc/lisa.md): the port to the Apple Lisa 2, its
  disks and image formats, the fonts, what works and what does not yet, and
  how it works.

## Building

You need Docker. `./dmake` builds the build container the first time and
runs `make` in it:

```
./dmake
```

That writes `cpm68kmac.dsk`. `./dmake cpmhd softhd hddiskmaker` makes the
three hard disks, `./dmake lisa` the Lisa's diskette and ProFile, and
`./dmake lisasoft` its software ProFile. See [Building](doc/building.md) for
the options, such as `LAYOUT=ES`.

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
- The IBM MDA font of the Lisa (`third_party/oldschool-pc-fonts`) is VileR's,
  from the Ultimate Oldschool PC Font Pack, under CC BY-SA 4.0.

No Apple code or data is part of this project: the Mac ROM, Monaco and the
System file come from what you own, the Lisa's boot ROM is downloaded by
izlisa, and the System 6.0.8 of the hard disk image is downloaded when it is
built, as is the Lisa's font with `FONT=lisa`. The software of
`cpm68kmac_software.hda` and `cpm68klisa_software.image` is downloaded when
they are built, and is not part of this project either.
