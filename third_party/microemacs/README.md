# MicroEMACS

Dave G. Conroy's MicroEMACS, a small Emacs-like screen editor. The port to
CP/M-68K was made by "ENIC" in April 1997. The boot disk carries it as
`ME.68K`, along with its key table `ME.TXT`.

- These files are the contents of `me68k.zip` from the Unofficial CP/M Web
  Site, exactly as published: <http://www.cpm.z80.de/download/me68k.zip>
  (SHA-256 `9d82a98ceaf91c6aa72cab90dec0e5bea01dd5725271a71f4b2c5cd323047179`).
- `make` compiles it with Alcyon C in `build/me`. Before that,
  `tools/microemacs.py` sets `ED.H` for this console: VT52 output, and no
  VT100 keypad. The modules are put into a library and linked the way
  `ARCHIV.SUB` and `MERLINK.SUB` do it.
- `ANSI.C` and `TCAP.C` are not used. Neither are the `.SUB` scripts, which
  are kept as published.

## Use

`ME FILE.TXT` opens a file. The basic keys are in `ME.TXT`
(`MORE ME.TXT`), for example:

| Keys | Action |
|---|---|
| ^X^S | save |
| ^X^C | quit |
| ^S | search |
| ^K, ^Y | kill and yank |

The Mac Plus keyboard has no Esc key, so Meta commands (`ESC V`, `ESC <`…)
start with the keypad's Clear key or with Ctrl+[.

## License

`MAIN.C` says: "This program is in public domain; written by Dave G.
Conroy." Conroy released MicroEMACS into the public domain in the 1980s,
before the later, restricted versions by Daniel Lawrence. The other `.C`
files carry no notice of their own.

`STDIO.H` and `PORTAB.H` are Digital Research's Alcyon C headers. They are
under the CP/M license in `../dist/LICENSE.md`.
