# m68 in this project

m68 is David Lee's 68000 emulator. It runs DRI's CP/M-68K tools (Alcyon
C, AS68 and LO68) on Linux for the build. `README.md` and `LICENSE` (CC0 1.0)
are the author's own.

These files come from <https://github.com/davidly/m68>, commit
`e33fc954343b314721b9e6ebfef8ff53c8450f9f` (1 December 2026). Only the files
the build uses are kept here, unchanged:

- `m68.cxx`, `m68000.cxx`, `m68000.hxx`, `djl_*.hxx`, `djltrace.hxx` and
  `linuxem.h`, the emulator's source. `docker/Dockerfile` compiles them.
- From `cpm/`, the Alcyon C compiler passes (`CP68.68K`, `C068.68K` and
  `C168.68K`), `AS68.68K` with its `AS68SYMB.DAT`, `LO68.68K` and
  `NM68.68K`. The Makefile copies them into `build/sys`.

The rest of that repository (other compilers, tests and the DRI manuals in
PDF) is not needed here.
