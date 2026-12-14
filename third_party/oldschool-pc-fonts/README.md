# The IBM MDA font, from the Ultimate Oldschool PC Font Pack

The console font of CP/M-68K on the Lisa 2: VileR's remake of the 9x14 font
of IBM's Monochrome Display Adapter, from *The Ultimate Oldschool PC Font
Pack*, <https://int10h.org/oldschool-pc-fonts/>.

- `BmPlus_IBM_MDA.otb` is that file exactly as published, the bitmap
  version with the extended ("Plus") character set, from
  `otb - Bm (linux bitmap)/` in `oldschool_pc_font_pack_v2.2_FULL.zip`, version
  2.2 of 2020-11-21 (SHA-256 of the zip
  `21b3c0a3770ef0afc46564760613d7b078f4fcc9ed93db4b829a440b68822e08`). Its own SHA-256 is
  `49c7edb4f7ae3d9f3b11063a46290128de823edd9eae60c8765c23a16f6cfb5e`.
- `LICENSE.TXT` is the pack's license, unchanged.

The MDA's screen is 720x350 pixels, a little narrower than they are tall,
as the Lisa's 720x364: its font has the shape it was drawn for on the Lisa,
with 80 columns of 9 pixels across the screen.

`tools/lisafont.py` reads the bitmaps of the file and writes the 192
characters of ISO 8859-1 the BIOS draws ($20-$7E and $A0-$FF, and a shaded
block for the others) as an AS68 table, `build/lisa/FONT.S`, which goes into
CP/M on the Lisa diskette. Nothing else of the pack is used.

## License

The Ultimate Oldschool PC Font Pack is (c) 2016-2020 VileR, under the
Creative Commons Attribution-ShareAlike 4.0 International License
(`LICENSE.TXT`, or <https://creativecommons.org/licenses/by-sa/4.0/>).

The table `tools/lisafont.py` makes from it, and so the font in a Lisa
diskette built with it, is adapted from VileR's work and under the same
license. The rest of this project, under the MIT license, does not depend
on it: the Lisa diskette can be built with another font (`FONT=x11`).
