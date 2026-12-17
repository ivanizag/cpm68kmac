# CP/M-68K on the Lisa 2

A first port of CP/M-68K to the Apple Lisa 2 (the Lisa 2/5, boot ROM
revision H), from a 400K Sony diskette or a ProFile. It shares the CCP and
BDOS, the build, the console and the disk buffering with the Macintosh port;
the boot block and the BIOS are its own, in `src/lisa`. It has been run only
on the [izlisa](https://github.com/ivanizag/izlisa) emulator so far.

<img src="images/lisa.png" width="720" alt="CP/M-68K started from a diskette on a Lisa 2, after DIR and STAT">

## Building and running it

```
./dmake lisa
```

This writes `cpm68klisa_floppy.dc42`, a 400K diskette, and
`cpm68klisa_profile.image`, a 5MB ProFile, with the same CP/M and the same
programs. The diskette is a Disk Copy 4.2 image, as Floppy Emu and the Lisa
emulators take it. The ProFile is a `.image`: its blocks one after the other
from block 0, each its 20-byte tag and then its 512 bytes, as the ProFile
sends them. That is what Cameo/Aphid, ArcaneByte's emulator and ESProFile
take on their SD card, and izlisa too; they tell a 5MB from a 10MB ProFile by
the size of the file.

```
./dmake lisasoft
```

This writes `cpm68klisa_software.image`, a 10MB ProFile with the programs of
the Mac's software disk, in the same six drives (see [The software
disk](software-disk.md#on-the-lisa-2)).

In izlisa, with the parameter memory blank, the boot ROM starts the ProFile
if there is one, and the diskette if not:

```
izlisa -pram "" cpm68klisa_floppy.dc42
izlisa -pram "" -profile cpm68klisa_profile.image
izlisa -pram "" -profile cpm68klisa_software.image cpm68klisa_floppy.dc42
```

The drives are as on the Mac: A: is the diskette, B: is no drive (a Lisa 2
has one), and C: to H: are the CP/M partitions of the ProFile, listed as CP/M
starts. CP/M starts on A: from the diskette, and on C: from the ProFile. To
start from the diskette with a ProFile there too, choose it as the startup
disk in the parameter memory, or at the boot menu: Apple-3 (Startup From),
then Apple-2. A Floppy Emu in Lisa mode should take the diskette image as
it is, and Cameo/Aphid or ESProFile the ProFile's; neither has been tried.
The X/ProFile keeps its disks in a layout of its own.

`VERSION` works as for the Mac (see [Building](building.md)). `LISAFONT`
chooses the console font, which `tools/lisafont.py` writes for the Lisa
(`FONT` is the Mac's):

- `mda`, the default: the IBM MDA font, 9x14, in VileR's remake from the
  Ultimate Oldschool PC Font Pack (`third_party/oldschool-pc-fonts`, CC BY-SA
  4.0). The MDA's screen is 720x350, with pixels nearly the shape of the
  Lisa's, so its font looks on the Lisa as it was drawn.
- `lisa`, the font of the releases: the Lisa's own 10-pitch screen font,
  Modern 12 point (`TILE12R10S.F` in its `font.lib`), 9x13. It is Apple's:
  the build downloads the second diskette of the Lisa Pascal Workshop 3.0
  from Bitsavers into `build/cache`, checks its SHA-256, and takes the font
  from it; nothing of it goes into the repository. It has no glyphs for some
  of ISO 8859-1, which are drawn without their accent, or as a box.
- `x11` or `monaco`: the Mac's fonts, 6 pixels wide, drawn 9 wide with
  columns 0, 2 and 4 doubled.
- a file: a bitmap font in OpenType (`.otb`), or a Mac console font (`.s`).

## What works

- **The boot**, from the Sony drive or the ProFile, with 512K, 1MB, 1.5MB
  or 2MB.
- **The console**: 80x24, with the same escapes as on the Mac (VT52 and some
  of the H19's, see [What is supported](supported.md)). The Lisa's pixels
  are two wide for three high, so the font is one drawn 9 pixels wide for
  such pixels (the IBM MDA's, see above), and the 80 columns fill the
  720-pixel screen. BEL beeps.
- **The keyboard**, US layout. The Lisa has no Control and no Escape key:
  the Apple key is Control, and so is Option; ESC is Clear, on the keypad,
  or Apple-[.
- **The diskette**, the Sony drive, read and written, 400K. Its format is
  that of the Mac's 400K disk (`mac400` in `tools/diskdefs`): 50 tracks of
  8K, the first 5 for the boot block and CP/M, 64 directory entries, 2K
  blocks, 358K for files.
- **The ProFile**, on the built-in parallel port, read and written. Its
  first 64K hold the boot block and CP/M; up to six CP/M partitions follow,
  drives C: to H:, each in the format of a Mac SCSI partition of its size
  (`tools/cpmhd.py`): 4K blocks up to 16MB, 8K up to 32MB, 16K up to 64MB,
  1024 directory entries. `cpm68klisa_profile.image` has one, of 4,800K for
  files, on a 5MB ProFile. With no ProFile, or none of its partitions,
  C: is a select error.
- **The TPA** runs from the end of CP/M up to the screen, whatever the
  memory: 926K on a 1MB Lisa.
- **The programs** of the Mac's 400K disk: PIP, STAT, SD, INIT, DDT, ED,
  DUMP, MORE and FIND, and EJECT; and, on the software disk, those of the
  Mac's, compilers, editors, WordStar, dBASE II and the games, but SETUP,
  which is the Mac's own. Its user area 10 of C: rebuilds the
  Lisa's CP/M, as on the Mac.
- **EJECT** ejects the diskette, as on the Mac: `EJECT` or `EJECT A:`.
  When A: is the current drive, it waits for another diskette before CP/M
  goes on, and CP/M reads it as a new one.
- **Apple-Shift-1**, with the 1 above the Q or the keypad's, ejects the
  diskette whenever a program reads the keyboard, as Command-Shift-1 on
  the Mac; the welcome message says so.
  CP/M is not told: after putting in another diskette, press ^C at the
  prompt so that it reads the new one. The Office System's Apple-E is ^E
  here, which WordStar and others use. The Lisa 2's drive has no eject
  button the BIOS can see: EJECT, Apple-Shift-1 and the power switch are
  the ways out.
- **The power switch** switches the Lisa off: the diskette comes out, and what CP/M still had to write is written
  first. CP/M sees it when it reads the keyboard, at the prompt or in a
  program that waits for a key; a program that doesn't, finishes first. A
  file that a program has open and not closed is lost, as in any CP/M.

## Not yet

- **More drives**: the ProFiles of a parallel card, and the Widget of the
  Lisa 2/10.
- **The serial ports**: LIST and PUNCH send nothing, READER gives ^Z.
- **Key repeat**: the Lisa keyboard does not repeat keys, and CP/M doesn't
  either yet.
- **Other layouts**, and SETUP: the Lisa's BIOS keeps its settings
  as the Mac's does, but there is no SETUP for it yet.
- **Real hardware**: nothing has been tried on a real Lisa.

## How it works

- **The boot.** The boot ROM reads the first block of the diskette (sector
  0 of track 0, with its 12-byte tag) or of the ProFile (with a 20-byte
  tag) to `$20000`, and jumps there if the tag's file id (bytes 4-5) is
  `$AAAA`. The tags are not in a plain image: `tools/mklisa.py` makes the
  Disk Copy 4.2 image and the `.image` with the first block's tag set. The ProFile's boot
  block also holds the table of its CP/M partitions, at `$160`: `CPMDRVS!`,
  their count, and for each its first block, its blocks and a name. The boot block
  (`src/lisa/lboot.s`), the same on both, copies itself under where CP/M
  goes and loads CP/M from the blocks that follow with the ROM's own read,
  `TWGREAD` or `PROREAD` (at `$FE0094` and `$FE0090` in its jump table),
  then clears CP/M's bss and jumps to it. The ROM leaves the device it
  started in `BOOTDVCE` (`$1B3`): 1 for the Sony, and 2 for the ProFile,
  or 0 when the parameter memory names device 0, which a Lisa 2 takes for
  the ProFile too.
- **Memory.** The ROM maps the memory from 0 and leaves the screen's
  address at `$110`, the top 32K. CP/M is linked at `$2000`, above the
  ROM's low memory, with its stack under it; the TPA starts at its end,
  which `tools/mklisa.py` writes into the BIOS (`_cpmend`), and stops at the
  screen.
- **The screen.** The page is 32768 bytes and the 364 lines shown take
  32760: the video reads the last 4 words at the start of the vertical
  retrace and keeps their last pixel through it, which must be black, or
  the retrace shows as diagonal lines (the
  [Lisa Hardware Manual](https://bitsavers.org/pdf/apple/lisa/hardware/Lisa_Hardware_Manual_Sep82.pdf),
  4.2 and 4.5.3). Clearing the screen paints those 4 words black. The boot
  ROM's listing has a comment for the same (INVTST, "rewrite last 4 words
  of screen page to avoid retrace line"), but in revision H its code is
  left out.
- **The keyboard.** The keyboard COPS sends a byte on VIA1 for each key
  that goes down or up, and the ROM leaves its interrupt (CA1, level 2) on.
  The BIOS takes the level 2 vector and queues the bytes; the key codes go
  through a layout table in the format of the Mac's
  (`tools/lisakeys.py`). Interrupt level 1, the floppy controller and the
  vertical retrace, stays masked.
- **The floppy.** The 6504 floppy controller shares memory with the
  processor at `$FCC001`. The BIOS reads and writes sectors as the ROM's
  `TWGREAD` reads them: the drive, side, sector and track, the function, the
  go byte `$81`, then FDIR on VIA1 for the end. A write gives the sector a
  tag of zeros, and the boot block's tag its `$AAAA`. As it starts, the
  BIOS enables the controller's interrupts for the Sony as the ROM does
  before it starts a diskette, which it has not done when it started the
  ProFile. BIOS function 51, for EJECT, ejects as the ROM's `EJCTDSK`
  (function 2, unclamp), with its timeout; function 52 tells whether there
  is a diskette from the byte at `$FCC041` (index `$20` of the shared
  memory), `$FF` while one is clamped, which the Office System reads too.
- **The ProFile.** It talks on the parallel port VIA, at `$FCD901`: the
  bytes on port A, the handshake on port B (BSY, CMD, DIR, the cable's
  OCD). The BIOS follows the ROM's `PROREAD`, with its timeouts and retries:
  CMD low, the drive replies `$01`, the Lisa answers `$55`; the six bytes
  of the command (read or write, the block, retries 10, sparing threshold
  3); CMD low again, the reply is the command plus 2. A read then takes 4
  status bytes, the 20 of the tag and the 512 of the data. The ROM never
  writes: a write sends the tag and the data, lowers CMD for the reply
  `$06`, waits while the drive writes, and takes the status. Interrupts
  are off during a transfer, as in the ROM.
- **The beep** is the ROM's `TONE`, at `$FE00B8`, with the boot menu's
  pitch, length and volume.
- **The power switch.** The COPS sends the reset code `$80 $FB` and waits
  to be told to switch off. The BIOS does what the ROM's `PowerOff` does:
  it ejects the diskette, after writing back the track buffers, sends the
  floppy controller to loop in its ROM, out of the shared memory where the
  parameter memory is (`$89`, DIE), turns the contrast off (`$FF` into the
  latch, as `CONOFF`), waits a second, and sends the COPS the command `$21`,
  power off, through the ROM's `COPSCMD`, at `$FE00A8`. The ROM waits for
  DIE with its `CMDCHK`, which waits for DSKDIAG as well, and the
  controller looping gives none: a timeout of seconds. The BIOS waits for
  the go byte only. If the Lisa is still on two seconds later, CP/M goes
  on with the contrast back, but the floppy drive gone until it starts
  again.

The sources: [Lisa Boot ROM Asm
Listing](https://bitsavers.org/pdf/apple/lisa/firmware/Lisa_Boot_ROM_Asm_Listing.TEXT),
revision H, the [Lisa Hardware
Manual](https://bitsavers.org/pdf/apple/lisa/hardware/Lisa_Hardware_Manual_Sep82.pdf)
of September 1982, and izlisa's notes on the hardware
([plan.md](https://github.com/ivanizag/izlisa/blob/main/doc/plan.md)).

## Testing it

```
tests/lisa.py --izlisa PATH/TO/izlisa/headless
tests/lisasoft.py --izlisa PATH/TO/izlisa/headless [--make]
```

See [the tests](../tests/README.md#the-lisa-2).
