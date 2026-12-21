# What is supported

**Machine.** A Macintosh Plus with 1MB of memory or more, its 800K floppy
drives, and SCSI disks. CP/M sits at `$E8000`, just under 1MB; the TPA runs
from the top of the Mac system heap up to CP/M, about 900K. With less than
1MB, as on a 512Ke, it says that there is not enough memory and stops.

The 400K disk (`cpm68kmac_400.dsk`, `make disk400`) is for the Macintosh 128K
and 512K, with the 64K ROM and a 400K drive, and starts on a 512Ke and a Plus too. CP/M
sits just under the screen of a 128K, from about `$F900` to `$1A700`, and
the TPA, from the system heap up to it, is about 40K. That BIOS has no
SCSI disks and one track buffer instead of four, and BIOS 53 and 54 return
-1. The disk has PIP, STAT, ED, DDT, DUMP, SD, INIT, MORE, FIND, SETUP and
EJECT; its PIP is patched to see a TPA that ends below 64K
(`tools/hitpa.py`). The keyboards of the 128K and the 512K have no keypad:
ESC is Command-[.

**Disks.** Drives A: and B: are the internal and external 800K floppy
drives. When CP/M starts from the external drive, as from a Floppy Emu with
the internal drive empty, A: is the external drive and B: the internal one,
and the boot screen says so: CP/M goes on with the disk it started from, and
`SETUP` saves there. A disk is 1600 blocks of 512 bytes, seen as 100 tracks
of 64 128-byte sectors. Tracks 0-7 hold the Mac boot blocks and CP/M, which
leaves 732K for files and 128 directory entries. `tools/diskdefs` describes
the format to cpmtools (`-f mac800`), so you can copy files to and from
images with `cpmcp` and `cpmls`. The 800K disk does not read 400K disks.

The 400K disk is single-sided: 800 blocks, 50 tracks. Tracks 0-4 hold the
boot blocks and CP/M, which leaves 360K for files and 64 directory entries
(`-f mac400`). Its CP/M reads only 400K disks, in either drive.

Drives C: to H: are the `CPM68K` partitions on SCSI disks, up to 64M each
(see [The disk format](how-it-works.md#the-disk-format)). CP/M has no
folders: each drive has one directory, split into user areas 0 to 15
(`USER n`).

**Console.** 80 columns by 24 lines on the 512x342 screen, with the
ISO 8859-1 character set. It understands BS, TAB, CR, LF, FF and ^Z
(clear the screen), BEL (^G), which beeps with the ROM's `SysBeep` at the
volume of the Control Panel, and these VT52 escapes:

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

The British, German and French layouts are Apple's, taken from the
keyboard layout (`KCHR`) of each country's System 6 as it applies to the
Plus keyboard (keyboard type 11 in the `itlk` resource), which gives exactly
the keycaps of the Spanish keyboard above. Every country's Plus keyboard has
the US shape, without the extra key of Apple's later ISO keyboards. British
is the US layout with `£` on Shift-3 (`#` on Option-3), `` ` ~`` at the top
left and `\ |` beside the space bar. German has `y` and `z` swapped, `ß`
right of `0`, then a dead `´` (`` ` `` with Shift), `ü`, `ö`, `ä`, `< >`
beside the space bar, `@ £` at the top left, and `@` on Option-Shift-1 too.
French is AZERTY, with the digits on Shift, `` ` `` (dead) and `£` at the
top left and `< >` beside the space bar. With Option they give what Apple's
do, where ISO 8859-1 has it; a dead `~` is a plain `~`, as the dead keys are
`` ` ´ ^ ¨`` only. [tools/keyboards](../tools/keyboards) has the layouts as
taken out by [tools/kchr.py](../tools/kchr.py).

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
- Command-Shift-1 and Command-Shift-2 eject the disk in the internal or the
  external drive whenever a program reads the keyboard, as on the Mac. CP/M
  is not told: after putting in another disk, press ^C at the prompt so that
  it reads the new one. `EJECT` does that by itself.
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
