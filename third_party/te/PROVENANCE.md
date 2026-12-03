# TE in this project

TE is a small full-screen text editor for CP/M by Miguel García /
FloppySoftware. The boot disk carries it as `TE.68K`.

- The other files in this directory are the files of TE that this port
  uses, exactly as published in <https://github.com/MiguelVis/te> at commit
  `95d1d33be82513825bd7d455f0f5af06539a6b9f` (21 June 2023, TE v1.73).
  They are the editor's modules, `te_ansi.c` (the adaptation ours is made
  from), the configuration files `TE.CF` and `TE_ANSI.CF`, `copying.txt`
  and the author's `README.MD`. Everything about this port is in this file.
- `src/te/te_mac.c` is the adaptation to this Mac's console. It is made
  from `te_ansi.c`, and it holds the configuration in C. `src/te/temac.h`
  does the work of MESCC's headers.
- `tools/te.py` makes the sources fit Alcyon C. TE was written for MESCC,
  a C compiler for the Z80 with 16-bit pointers. The script fixes the
  pointer types, removes the Z80 code and the `//` comments, and renames
  the identifiers that Alcyon would confuse (it tells names apart by their
  first 8 characters only). The renames are listed in
  `build/te/RENAMES.TXT`.
- `make` compiles all of it with Alcyon C in `build/te`, as one
  compilation unit, the way `te_ansi.c` includes the other modules.

## Use

`TE FILE.TXT` opens a file (TE says "Can't open" if it does not exist yet:
press ESC, write the text, and give the name when saving). ESC opens the
menu, with options such as Save, save As and eXit. The keys are mostly
WordStar's:

| Keys | Action |
|---|---|
| ^E ^X ^S ^D | up, down, left, right |
| ^R ^C | page up, page down |
| ^V ^A | start, end of line |
| ^P ^F | start, end of text |
| ^H (Backspace), ^G | delete left, delete right |
| ^B S, ^B E, ^B U | block start, end, unset |
| ^U ^O ^W | cut, copy, paste |
| ^Y | delete line or block |
| ^K ^L | find, find next |
| ^J | go to line |
| ^Q | run a macro |

These are TE's `TE_ANSI.CF` keys, with these changes:

- The Mac keyboard has no DEL key. Delete right moves from DEL to ^G,
  delete line or block moves from ^G to ^Y, and macros move from ^Y to ^Q.
- The arrows up, down and right work. The left arrow sends the same code
  as Backspace, so it deletes; use ^S to move left.
- ESC is the keypad's Clear key, or Ctrl+[.

The console has no reverse video, so TE marks selected lines with `*`.
Saving keeps the previous version of the file as `TE.BKP`.

## License

TE is free software under the GNU General Public License, version 2 or
(at your option) any later version. The text of the license is in
`copying.txt`. Our adaptation (`src/te`) and the changes
`tools/te.py` makes are under the same license.

The GPL requires that whoever receives `TE.68K` can also get its source.
The complete source is in this repository: `third_party/te`,
`src/te` and `tools/te.py`.
