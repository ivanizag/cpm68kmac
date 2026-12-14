# The software disk

`./dmake softhd` builds `cpm68kmac_software.hda`, a 72MB disk with six CP/M
partitions full of software from the internet. The repository has only the
script that makes it, [tools/mksoft.py](../tools/mksoft.py): the programs
are downloaded into `build/soft/cache` and checked against the SHA-256 they
had when the script was written. Whatever their licenses, they are not part
of this project and go to no one but you. Put it on the SCSI bus as the
other hard disks ([Building](building.md#a-cpm-hard-disk)). It's bootable
too, so the Mac starts CP/M from it with no floppy (in izmac:
`izmac cpm68kmac_software.hda`):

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
same name that starts it ([src/run80/run80.s](../src/run80/run80.s)), so `ZORK1`
runs `COM ZORK1`. COM emulates the 8080 but not the Z80, so Z80 programs
are not included. Some 8080 programs did not run either, and are not on the
disk: JRT Pascal, NEVADA EDIT, F83 Forth (which is linked for low memory),
BASCOM and BDS C.

## On the Lisa 2

`./dmake lisasoft` builds `cpm68klisa_software.dc42`, the same disk for the
Lisa 2: a 10MB ProFile, as a Disk Copy 4.2 image, with the same six drives,
C: to H:, and the Lisa's CP/M in its first 64K, so the Lisa starts from it
(see [CP/M-68K on the Lisa 2](lisa.md)). The programs are the same, but
SETUP and EJECT, which are the Mac's own. DRI's nine distribution disks
are left out, to fit; they are on the Mac's disk. Each drive is as big as
its files, and the room left, some 2MB, is shared among them as they are
big: C: 1704K, D: 400K, E: 3952K, F: 1104K, G: 504K and H: 2000K. In user area 10 of C:, the sources are the
Lisa's BIOS, with DRI's C compiler, assembler and linker as they came: the
Mac's, built for its TPA, do not load above the Lisa's CP/M. `SUBMIT MAKE`
there rebuilds the Lisa's `CPM.SYS`, byte for byte the same too.
