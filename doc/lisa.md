# CP/M-68K on the Lisa 2

A first port of CP/M-68K to the Apple Lisa 2 (the Lisa 2/5, boot ROM
revision H), from a 400K Sony diskette. It shares the CCP and BDOS, the
build, the console and the disk buffering with the Macintosh port; the boot
block and the BIOS are its own, in `src/lisa`. It has been run only on the
[izlisa](https://github.com/ivanizag/izlisa) emulator so far.

<img src="images/lisa.png" width="720" alt="CP/M-68K started from a diskette on a Lisa 2, after DIR and STAT">

## Building and running it

```
./dmake lisa
```

This writes `cpm68klisa.dc42`, a Disk Copy 4.2 image of a 400K diskette.
In izlisa, with no ProFile and the parameter memory blank, the boot ROM
starts it by itself:

```
izlisa -pram "" cpm68klisa.dc42
```

With a ProFile or a startup disk in the parameter memory, choose the
diskette at the boot menu: Apple-3 (Startup From), then Apple-2. A Floppy
Emu in Lisa mode should take the image as it is; that has not been tried.

`VERSION` works as for the Mac (see [Building](building.md)). `FONT`
chooses the console font, which `tools/lisafont.py` writes for the Lisa:

- `mda`, the default: the IBM MDA font, 9x14, in VileR's remake from the
  Ultimate Oldschool PC Font Pack (`third_party/oldschool-pc-fonts`, CC BY-SA
  4.0). The MDA's screen is 720x350, with pixels nearly the shape of the
  Lisa's, so its font looks on the Lisa as it was drawn.
- `lisa`: the Lisa's own 10-pitch screen font, Modern 12 point
  (`TILE12R10S.F` in its `font.lib`), 9x13. It is Apple's: the build
  downloads the second diskette of the Lisa Pascal Workshop 3.0 from
  Bitsavers into `build/cache`, checks its SHA-256, and takes the font from
  it; nothing of it goes into the repository. It has no glyphs for some of
  ISO 8859-1, which are drawn without their accent, or as a box.
- `x11` or `monaco`: the Mac's fonts, 6 pixels wide, drawn 9 wide with
  columns 0, 2 and 4 doubled.
- a file: a bitmap font in OpenType (`.otb`), or a Mac console font (`.s`).

## What works

- **The boot**, from the Sony drive, with 512K, 1MB, 1.5MB or 2MB.
- **The console**: 80x24, with the same escapes as on the Mac (VT52 and some
  of the H19's, see [What is supported](supported.md)). The Lisa's pixels
  are two wide for three high, so the font is one drawn 9 pixels wide for
  such pixels (the IBM MDA's, see above), and the 80 columns fill the
  720-pixel screen. BEL beeps.
- **The keyboard**, US layout. The Lisa has no Control and no Escape key:
  the Apple key is Control, and so is Option; ESC is Clear, on the keypad,
  or Apple-[.
- **The disk**: A:, the Sony drive, read and written, 400K. Its format is
  that of the Mac's 400K disk (`mac400` in `tools/diskdefs`): 50 tracks of
  8K, the first 5 for the boot block and CP/M, 64 directory entries, 2K
  blocks, 358K for files.
- **The TPA** runs from the end of CP/M up to the screen, whatever the
  memory: 932K on a 1MB Lisa.
- **The programs** of the Mac's 400K disk: PIP, STAT, SD, INIT, DDT, ED,
  DUMP, MORE and FIND.

## Not yet

- **The ProFile**, and the hard disk drives it would give.
- **The serial ports**: LIST and PUNCH send nothing, READER gives ^Z.
- **Key repeat**: the Lisa keyboard does not repeat keys, and CP/M doesn't
  either yet.
- **Other layouts**, and SETUP and EJECT: the Lisa's BIOS keeps its settings
  as the Mac's does, but there is no SETUP for it yet.
- **A release image**: `cpm68klisa.dc42` is not in the releases.
- **Real hardware**: nothing has been tried on a real Lisa.

## How it works

- **The boot.** The boot ROM reads the first block of the diskette, sector
  0 of track 0, with its 12-byte tag, to `$20000`, and jumps there if the
  tag's file id (bytes 4-5) is `$AAAA`. The tags are not in a plain image:
  `tools/mklisa.py` makes the Disk Copy 4.2 image with the first block's
  tag set. The boot block (`src/lisa/lboot.s`) copies itself under where
  CP/M goes, loads CP/M from the blocks that follow with the ROM's own
  sector read (`TWGREAD`, at `$FE0094` in its jump table), clears CP/M's bss
  and jumps to it.
- **Memory.** The ROM maps the memory from 0 and leaves the screen's
  address at `$110`, the top 32K. CP/M is linked at `$2000`, above the
  ROM's low memory, with its stack under it; the TPA starts at its end,
  which `tools/mklisa.py` writes into the BIOS (`_cpmend`), and stops at the
  screen.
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
  tag of zeros, and the boot block's tag its `$AAAA`.
- **The beep** is the ROM's `TONE`, at `$FE00B8`, with the boot menu's
  pitch, length and volume.

The sources: [Lisa Boot ROM Asm
Listing](https://bitsavers.org/pdf/apple/lisa/firmware/Lisa_Boot_ROM_Asm_Listing.TEXT),
revision H, and izlisa's notes on the hardware
([plan.md](https://github.com/ivanizag/izlisa/blob/main/doc/plan.md)).

## Testing it

```
tests/lisa.py --izlisa PATH/TO/izlisa/headless
```

See [the tests](../tests/README.md#the-lisa-2).
