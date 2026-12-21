# CP/M-68K for the Macintosh Plus -- all-DRI build.
# Run through ./dmake, which runs this inside the cpm68mac-tools container.
# The DRI tools (Alcyon C, AS68, LO68, RELOC) run on Linux under m68.

CPMBASE = E8000          # where CP/M (CCP + BDOS + BIOS) is relocated to
# console font: an AS68 file, or monaco for Monaco 9, which tools/mkmacfont.py
# takes from the System 6.0.8 that tools/mkhd.py downloads (see their headers)
FONT    = src/bios/font.s
# shown at boot; the release workflow gives the tag
VERSION = dev
# settings at boot, which SETUP.68K changes: keyboard layout (tools/mkkeys.py
# has them) and background, WHITE or BLACK
LAYOUT  = US
VIDEO   = WHITE
# BASIC=1 puts EhBASIC on the boot disk (third_party/ehbasic: free for
# personal use only, see its README)
BASIC   = 0

B       = build/sys
DIST    = third_party/dist
DRIBIN  = third_party/m68/cpm
M68     = cd $(B) && m68

TOOLS   = AS68.68K AS68SYMB.DAT CP68.68K C068.68K C168.68K LO68.68K NM68.68K
DIST_FILES = $(DIST)/DISK8/CPMLIB $(DIST)/DISK3/CLIB $(DIST)/DISK1/RELOC.REL

DISK    = cpm68kmac.dsk
ME      = build/me
TE      = build/te
# files from the distribution put on the boot diskette.  The .REL ones go
# on as .68K: the CCP only runs .68K files, and the loader relocates either
DISKFILES = $(wildcard $(DIST)/DISK1/*.REL) $(DIST)/DISK1/DDT68000.68K \
            $(DIST)/DISK3/ED.REL $(DIST)/DISK2/DUMP.REL \
            $(DIST)/DISK4/MORE.REL $(DIST)/DISK4/FIND.REL $(ME)/ME.68K \
            $(TE)/TE.68K
# text files put on it as they are
DISKTEXT = third_party/microemacs/ME.TXT
ifeq ($(BASIC),1)
DISKFILES += $(B)/EHBASIC.68K
endif
# the disk: its cpmtools format, its size, and the 8K tracks its boot
# blocks and CP/M take
DISKFMT  = mac800
DISKSIZE = 819200
BOOTTRKS = 8
# set, CP/M ends at this address instead of starting at CPMBASE
CPMTOP   =
BIOSDEFS =

# make disk400, which is make SMALL=1 cpm68kmac_400.dsk: CP/M for the
# Macintosh 128K and 512K, on a 400K disk.  Its BIOS (bios.c with SMALL)
# has no SCSI and one track buffer, and CP/M ends where the screen of a
# 128K starts.  The disk has the programs that fit it, and the 128K.
ifeq ($(SMALL),1)
B        = build/sys400
DISK     = cpm68kmac_400.dsk
DISKFMT  = mac400
DISKSIZE = 409600
BOOTTRKS = 5
CPMTOP   = 1A700
BIOSDEFS = -DSMALL
DISKFILES = $(B)/PIP.REL $(DIST)/DISK1/STAT.REL $(DIST)/DISK1/SD.REL \
            $(DIST)/DISK1/INIT.REL $(DIST)/DISK1/DDT.REL $(DIST)/DISK1/DDT68000.68K \
            $(DIST)/DISK3/ED.REL $(DIST)/DISK2/DUMP.REL \
            $(DIST)/DISK4/MORE.REL $(DIST)/DISK4/FIND.REL
DISKTEXT =
endif

# make lisa, which is make LISA=1 cpm68klisa_floppy.dc42
# cpm68klisa_profile.image: CP/M for the Lisa 2, on a 400K Sony diskette, as
# Disk Copy 4.2, and on a 5MB ProFile, as a .image, the blocks with their
# tags, as the ProFile emulators take it; both with the tags the Lisa boot
# ROM wants (tools/mklisa.py).  Its own boot block and BIOS
# (src/lisa); CP/M goes low, at LISABASE, and the TPA runs from its end
# up to the screen, whatever the memory.
LISABASE = 2000
ifeq ($(LISA),1)
B        = build/lisa
DISK     = cpm68klisa_floppy.dc42
DISKFMT  = mac400
DISKSIZE = 409600
BOOTTRKS = 5
DISKFILES = $(DIST)/DISK1/PIP.REL $(DIST)/DISK1/STAT.REL $(DIST)/DISK1/SD.REL \
            $(DIST)/DISK1/INIT.REL $(DIST)/DISK1/DDT.REL $(DIST)/DISK1/DDT68000.68K \
            $(DIST)/DISK3/ED.REL $(DIST)/DISK2/DUMP.REL \
            $(DIST)/DISK4/MORE.REL $(DIST)/DISK4/FIND.REL $(B)/EJECT.68K
DISKTEXT =
endif
# the Lisa's console font, apart from the Mac's FONT, so that one make can
# build both: mda (the IBM MDA's, third_party/oldschool-pc-fonts), lisa
# (the Lisa's own, downloaded), x11 or monaco (the Mac's, drawn 9 pixels
# wide), or a file: see tools/lisafont.py
LISAFONT = mda

all: $(DISK)

disk400:
	$(MAKE) SMALL=1 cpm68kmac_400.dsk

lisa:
	$(MAKE) LISA=1 cpm68klisa_floppy.dc42 cpm68klisa_profile.image

$(B)/.tools:
	mkdir -p $(B)
	cp $(addprefix $(DRIBIN)/,$(TOOLS)) $(DIST_FILES) $(B)/
	touch $@

# Alcyon C: preprocess, parse, generate code, assemble
$(B)/BIOS.O: src/bios/bios.c $(B)/.tools
	cp $< $(B)/BIOS.C
	$(M68) CP68.68K $(BIOSDEFS) BIOS.C BIOS.I
	$(M68) C068.68K BIOS.I BIOS.1 BIOS.2 BIOS.3
	$(M68) C168.68K BIOS.1 BIOS.2 BIOS.S
	$(M68) AS68.68K -l -u BIOS.S
	test -s $@

$(B)/BIOSA.O: src/bios/biosa.s $(B)/.tools
	cp $< $(B)/BIOSA.S
	$(M68) AS68.68K -l -u BIOSA.S
	test -s $@

# FONT.S and KEYS.S are remade on every run but only change, and so only
# cause a rebuild, when FONT (LISAFONT) or LAYOUT names something else
ifeq ($(LISA),1)
THEFONT  = $(LISAFONT)
else
THEFONT  = $(FONT)
endif
ifeq ($(THEFONT),monaco)
FONTFILE = build/font/monaco.s
else
FONTFILE = $(THEFONT)
endif

ifeq ($(LISA),1)
# the Lisa's, made by tools/lisafont.py, and remade on every run but
# changed only when the font is
$(B)/FONT.S: FORCE tools/lisafont.py $(filter %.s %.otb,$(FONTFILE)) $(B)/.tools
	python3 tools/lisafont.py $(FONTFILE) > $@.new
	cmp -s $@.new $@ && rm $@.new || mv $@.new $@
else
$(B)/FONT.S: FORCE $(FONTFILE) $(B)/.tools
	cmp -s $(FONTFILE) $@ || cp $(FONTFILE) $@
endif

build/font/monaco.s: tools/mkmacfont.py tools/mkhd.py
	mkdir -p build/font
	python3 tools/mkhd.py --fetch system6.img
	python3 tools/mkmacfont.py build/cache/system6.img $@

$(B)/FONT.O: $(B)/FONT.S
	$(M68) AS68.68K -l -u FONT.S
	test -s $@

ifeq ($(LISA),1)
$(B)/KEYS.S: FORCE $(B)/.tools
	python3 tools/lisakeys.py $(LAYOUT) $(VIDEO) > $@.new
	cmp -s $@.new $@ && rm $@.new || mv $@.new $@
else
$(B)/KEYS.S: FORCE $(B)/.tools
	python3 tools/mkkeys.py bios $(LAYOUT) $(VIDEO) > $@.new
	cmp -s $@.new $@ && rm $@.new || mv $@.new $@
endif

# VERSION.S, the same way, when VERSION changes
$(B)/VERSION.S: FORCE $(B)/.tools
	python3 tools/mkversion.py '$(VERSION)' > $@.new
	cmp -s $@.new $@ && rm $@.new || mv $@.new $@

$(B)/VERSION.O: $(B)/VERSION.S
	$(M68) AS68.68K -l -u VERSION.S
	test -s $@

$(B)/KEYS.O: $(B)/KEYS.S
	$(M68) AS68.68K -l -u KEYS.S
	test -s $@

# SETUP.68K: the command that changes the settings
$(B)/SETUP.O: src/setup/setup.c $(B)/.tools
	cp $< $(B)/SETUP.C
	$(M68) CP68.68K SETUP.C SETUP.I
	$(M68) C068.68K SETUP.I SETUP.1 SETUP.2 SETUP.3
	$(M68) C168.68K SETUP.1 SETUP.2 SETUP.S
	$(M68) AS68.68K -l -u SETUP.S
	test -s $@

$(B)/SETUPS.O: src/setup/setups.s $(B)/.tools
	cp $< $(B)/SETUPS.S
	$(M68) AS68.68K -l -u SETUPS.S
	test -s $@

$(B)/LAYOUTS.O: tools/mkkeys.py $(wildcard tools/keyboards/*.txt) $(B)/.tools
	python3 tools/mkkeys.py setup > $(B)/LAYOUTS.S
	$(M68) AS68.68K -l -u LAYOUTS.S
	test -s $@

$(B)/SETUP.68K: $(B)/SETUPS.O $(B)/SETUP.O $(B)/LAYOUTS.O
	rm -f $@
	$(M68) LO68.68K -r -o SETUP.68K SETUPS.O SETUP.O LAYOUTS.O CLIB
	test -s $@

# EJECT.68K, with SETUP's start-up
$(B)/EJECT.O: src/eject/eject.c $(B)/.tools
	cp $< $(B)/EJECT.C
	$(M68) CP68.68K EJECT.C EJECT.I
	$(M68) C068.68K EJECT.I EJECT.1 EJECT.2 EJECT.3
	$(M68) C168.68K EJECT.1 EJECT.2 EJECT.S
	$(M68) AS68.68K -l -u EJECT.S
	test -s $@

# RUN80.68K, the CP/M-80 launcher of the software disk
# HDBOOT.O, the SCSI driver that makes a CP/M disk bootable (cpmhd.py
# takes its code out of the object)
$(B)/HDBOOT.O: src/hdboot/hdboot.s $(B)/.tools
	cp $< $(B)/HDBOOT.S
	$(M68) AS68.68K -l -u HDBOOT.S
	test -s $@

$(B)/RUN80.O: src/run80/run80.s $(B)/.tools
	cp $< $(B)/RUN80.S
	$(M68) AS68.68K -l -u RUN80.S
	test -s $@

$(B)/RUN80.68K: $(B)/RUN80.O
	rm -f $@
	$(M68) LO68.68K -r -o RUN80.68K RUN80.O
	test -s $@

$(B)/EJECT.68K: $(B)/SETUPS.O $(B)/EJECT.O
	rm -f $@
	$(M68) LO68.68K -r -o EJECT.68K SETUPS.O EJECT.O CLIB
	test -s $@

$(B)/BOOT.O: src/boot/boot.s $(B)/.tools
	cp $< $(B)/BOOT.S
	$(M68) AS68.68K -p BOOT.S > BOOT.LST
	test -s $@

# The Lisa's: its BIOS and its boot block
$(B)/LBIOS.O: src/lisa/lbios.c $(B)/.tools
	cp $< $(B)/LBIOS.C
	$(M68) CP68.68K LBIOS.C LBIOS.I
	$(M68) C068.68K LBIOS.I LBIOS.1 LBIOS.2 LBIOS.3
	$(M68) C168.68K LBIOS.1 LBIOS.2 LBIOS.S
	$(M68) AS68.68K -l -u LBIOS.S
	test -s $@

$(B)/LBIOSA.O: src/lisa/lbiosa.s $(B)/.tools
	cp $< $(B)/LBIOSA.S
	$(M68) AS68.68K -l -u LBIOSA.S
	test -s $@

$(B)/LBOOT.O: src/lisa/lboot.s $(B)/.tools
	cp $< $(B)/LBOOT.S
	$(M68) AS68.68K -p LBOOT.S > LBOOT.LST
	test -s $@

ifeq ($(LISA),1)
$(B)/CPM.SYS: $(B)/LBIOSA.O $(B)/LBIOS.O $(B)/FONT.O $(B)/KEYS.O $(B)/VERSION.O
	rm -f $(B)/CPM.REL $@
	$(M68) LO68.68K -r -ucpm -o CPM.REL CPMLIB LBIOSA.O LBIOS.O FONT.O KEYS.O VERSION.O CLIB
	$(M68) NM68.68K CPM.REL > CPM.NM
	-cd $(B) && m68 RELOC.REL -b$(LISABASE) CPM.REL CPM.SYS
	test -s $@
	python3 tools/dri.py info $@

$(B)/BOOTTRK.BIN: tools/mklisa.py $(B)/LBOOT.O $(B)/CPM.SYS
	python3 tools/mklisa.py boot $(B)/LBOOT.O $(B)/CPM.SYS $(B)/CPM.NM $@ $(BOOTTRKS)

$(DISK): $(B)/BOOTTRK.BIN tools/diskdefs tools/mklisa.py $(DISKFILES)
	rm -f $(B)/LISA.DSK
	cd tools && mkfs.cpm -f $(DISKFMT) -b ../$(B)/BOOTTRK.BIN ../$(B)/LISA.DSK
	for f in $(DISKFILES); do \
	  n=$$(basename $$f .REL); n=$${n%.68K}.68K; \
	  (cd tools && cpmcp -f $(DISKFMT) ../$(B)/LISA.DSK ../$$f 0:$$n) || exit 1; \
	done
	truncate -s $(DISKSIZE) $(B)/LISA.DSK
	cd tools && cpmls -f $(DISKFMT) ../$(B)/LISA.DSK
	python3 tools/mklisa.py dc42 $(B)/LISA.DSK $@ 'CP/M-68K for the Lisa'

# the ProFile, 5MB: the same boot block and CP/M, in 64K, then one CP/M
# partition, C:, with the same programs (tools/mklisa.py)
PROTRKS  = 8
$(B)/PROTRK.BIN: tools/mklisa.py $(B)/LBOOT.O $(B)/CPM.SYS
	python3 tools/mklisa.py boot $(B)/LBOOT.O $(B)/CPM.SYS $(B)/CPM.NM $@ $(PROTRKS)

cpm68klisa_profile.image: $(B)/PROTRK.BIN tools/mklisa.py tools/cpmhd.py $(DISKFILES)
	python3 tools/mklisa.py profile $@ $(B)/PROTRK.BIN 9728 CP/M-68K \
	  $(foreach f,$(DISKFILES),$(patsubst %.REL,%.68K,$(notdir $(f)))=$(f))

else
# Link the BIOS with DRI's CCP+BDOS library, then fix it at CPMBASE
$(B)/CPM.SYS: $(B)/BIOSA.O $(B)/BIOS.O $(B)/FONT.O $(B)/KEYS.O $(B)/VERSION.O
	rm -f $(B)/CPM.REL $@
	$(M68) LO68.68K -r -ucpm -o CPM.REL CPMLIB BIOSA.O BIOS.O FONT.O KEYS.O VERSION.O CLIB
	$(M68) NM68.68K CPM.REL > CPM.NM
	-base=$(if $(CPMTOP),$$(python3 tools/dri.py base $(B)/CPM.REL $(CPMTOP)),$(CPMBASE)); \
	  cd $(B) && m68 RELOC.REL -b$$base CPM.REL CPM.SYS
	test -s $@
	python3 tools/dri.py info $@

$(B)/BOOTTRK.BIN: tools/mkdisk.py $(B)/BOOT.O $(B)/CPM.SYS $(B)/FONT.O
	python3 tools/mkdisk.py $(B)/BOOT.O $(B)/CPM.SYS $(B)/FONT.O $@ $(BOOTTRKS)
endif

# what was chosen for the disk, remade on every run but changed only when
# the choice is, so that changing BASIC remakes the disk
$(B)/DISKOPTS: FORCE $(B)/.tools
	echo "BASIC=$(BASIC)" > $@.new
	cmp -s $@.new $@ && rm $@.new || mv $@.new $@

# PIP for the 400K disk, made to see a TPA that ends below 64K (see
# tools/hitpa.py)
$(B)/PIP.REL: $(DIST)/DISK1/PIP.REL tools/hitpa.py $(B)/.tools
	python3 tools/hitpa.py $< $@

# EhBASIC, changed by tools/ehbasic.py to run here
$(B)/EHBASIC.S: third_party/ehbasic/ehbasic.s tools/ehbasic.py $(B)/.tools
	python3 tools/ehbasic.py $< $@

$(B)/EHBASIC.O: $(B)/EHBASIC.S
	rm -f $@
	$(M68) AS68.68K -u EHBASIC.S > EHBASIC.LOG
	test -s $@

$(B)/EHBASIC.68K: $(B)/EHBASIC.O
	rm -f $@
	$(M68) LO68.68K -r -o EHBASIC.68K EHBASIC.O
	test -s $@

# TE, Miguel Garcia's editor (third_party/te), with our adaptation in
# src/te: tools/te.py makes it fit Alcyon C.  te_mac.c includes the rest,
# so it is one compilation.
TEHDRS = $(DIST)/DISK4/STDIO.H $(DIST)/DISK4/CTYPE.H $(DIST)/DISK4/PORTAB.H

$(TE)/.src: tools/te.py $(wildcard third_party/te/*) \
            $(wildcard src/te/*) $(B)/.tools
	python3 tools/te.py third_party/te src/te $(TE)
	cp $(addprefix $(B)/,$(METOOLS)) $(DIST)/DISK3/S.O $(TEHDRS) $(TE)/
	touch $@

$(TE)/TE_MAC.O: $(TE)/.src
	cd $(TE) && m68 CP68.68K TE_MAC.C TE_MAC.I
	cd $(TE) && m68 C068.68K TE_MAC.I TE_MAC.1 TE_MAC.2 TE_MAC.3 -f
	cd $(TE) && m68 C168.68K TE_MAC.1 TE_MAC.2 TE_MAC.S
	cd $(TE) && m68 AS68.68K -l -u TE_MAC.S
	test -s $@

$(TE)/TE.68K: $(TE)/TE_MAC.O
	rm -f $@
	cd $(TE) && m68 LO68.68K -r -u_nofloat -o TE.68K S.O TE_MAC.O CLIB
	test -s $@

# MicroEMACS, Dave Conroy's (third_party/microemacs), compiled with
# Alcyon C in a directory of its own: some of its file names are the
# BIOS's too.  tools/microemacs.py sets it for the VT52 console.
MEMODS = MAIN BASIC BUFFER DISPLAY FILE FILEIO LINE RANDOM REGION SEARCH \
         SPAWN TERMIO VT52 WINDOW WORD
METOOLS = CP68.68K C068.68K C168.68K AS68.68K AS68SYMB.DAT LO68.68K CLIB

$(ME)/.src: tools/microemacs.py $(wildcard third_party/microemacs/*) $(B)/.tools
	python3 tools/microemacs.py third_party/microemacs $(ME)
	cp $(addprefix $(B)/,$(METOOLS)) $(DIST)/DISK3/S.O $(ME)/
	touch $@

$(ME)/%.O: $(ME)/.src
	cd $(ME) && m68 CP68.68K $*.C $*.I
	cd $(ME) && m68 C068.68K $*.I $*.1 $*.2 $*.3 -f
	cd $(ME) && m68 C168.68K $*.1 $*.2 $*.S
	cd $(ME) && m68 AS68.68K -l -u $*.S
	test -s $@

$(ME)/BIOS.O: $(ME)/.src
	cd $(ME) && m68 AS68.68K -l -u BIOS.S
	test -s $@

# A CP/M command line holds 126 characters, too few to name every module
# to LO68: they go into a library first, a few at a time, as ARCHIV.SUB does.
# LO68 reads a library once, in order: VT52 before TERMIO, which it calls
$(ME)/ME.LIB: $(addprefix $(ME)/,$(addsuffix .O,$(MEMODS)))
	rm -f $@
	cp $(DIST)/DISK4/AR68.REL $(ME)/
	cd $(ME) && m68 AR68.REL rv ME.LIB VT52.O BASIC.O BUFFER.O DISPLAY.O FILE.O FILEIO.O LINE.O
	cd $(ME) && m68 AR68.REL rv ME.LIB RANDOM.O REGION.O SEARCH.O SPAWN.O TERMIO.O
	cd $(ME) && m68 AR68.REL rv ME.LIB WINDOW.O WORD.O
	test -s $@

$(ME)/ME.68K: $(ME)/MAIN.O $(ME)/ME.LIB $(ME)/BIOS.O
	rm -f $@
	cd $(ME) && m68 LO68.68K -r -u_nofloat -o ME.68K S.O MAIN.O ME.LIB BIOS.O CLIB
	test -s $@

ifneq ($(LISA),1)
$(DISK): $(B)/BOOTTRK.BIN tools/diskdefs $(DISKFILES) $(DISKTEXT) $(B)/SETUP.68K $(B)/EJECT.68K $(B)/DISKOPTS
	rm -f $@.tmp
	cd tools && mkfs.cpm -f $(DISKFMT) -b ../$(B)/BOOTTRK.BIN ../$@.tmp
	for f in $(DISKFILES) $(B)/SETUP.68K $(B)/EJECT.68K; do \
	  n=$$(basename $$f .REL); n=$${n%.68K}.68K; \
	  (cd tools && cpmcp -f $(DISKFMT) ../$@.tmp ../$$f 0:$$n) || exit 1; \
	done
	for f in $(DISKTEXT); do \
	  (cd tools && cpmcp -f $(DISKFMT) ../$@.tmp ../$$f 0:$$(basename $$f)) || exit 1; \
	done
	truncate -s $(DISKSIZE) $@.tmp
	mv $@.tmp $@
	cd tools && cpmls -f $(DISKFMT) ../$@
endif

# A hard disk for a BlueSCSI (make hddiskmaker): System 6.0.8, downloaded,
# and CP/M Disk Maker (src/maker/maker.s), a Mac application that writes the
# boot disk to a floppy.  See tools/mkapp.py and tools/mkhd.py.
# make cpmhd: a disk with only CP/M on it, two 16M partitions, the first
# with the files of the boot disk.  See tools/cpmhd.py.
MK = build/maker
HD = cpm68kmac_diskmaker.hda
CPMHD = cpm68kmac.hda

$(MK)/MAKER.O: src/maker/maker.s $(B)/.tools
	mkdir -p $(MK)
	cp $< $(MK)/MAKER.S
	cp $(B)/AS68.68K $(B)/AS68SYMB.DAT $(MK)/
	cd $(MK) && m68 AS68.68K -p MAKER.S > MAKER.LST
	test -s $@

$(MK)/MAKER.BIN: tools/mkapp.py $(MK)/MAKER.O $(DISK)
	python3 tools/mkapp.py $(MK)/MAKER.O $(DISK) $@

$(HD): tools/mkhd.py $(MK)/MAKER.BIN
	python3 tools/mkhd.py $(MK)/MAKER.BIN $@

$(CPMHD): tools/cpmhd.py $(DISK) $(B)/BOOTTRK.BIN $(B)/HDBOOT.O
	rm -f $@.tmp
	python3 tools/cpmhd.py new $@.tmp 16 16 --boot $(B)/BOOTTRK.BIN $(B)/HDBOOT.O
	python3 tools/cpmhd.py fill $@.tmp 0 --from $(DISK)
	mv $@.tmp $@

# the same with CP/M Disk Maker as the Finder, which the Mac then starts
$(MK)/TEST.HDA: tools/mkhd.py $(MK)/MAKER.BIN
	python3 tools/mkhd.py --test $(MK)/MAKER.BIN $@

hddiskmaker: $(HD)

# A SCSI disk full of software, downloaded, in six CP/M partitions (make
# softhd): see tools/mksoft.py.
SOFTHD = cpm68kmac_software.hda

$(SOFTHD): tools/mksoft.py tools/getsoft.py tools/cpmhd.py $(DISK) $(B)/RUN80.68K \
           $(B)/EHBASIC.68K $(B)/BOOTTRK.BIN $(B)/HDBOOT.O
	python3 tools/mksoft.py $@.tmp
	mv $@.tmp $@

softhd: $(SOFTHD)

# The same software for the Lisa 2, on a ProFile (make lisasoft): the six
# partitions are C: to H: there too, and the Lisa's CP/M is in the boot
# area.  The programs come from the Mac's build, the system from the
# Lisa's.
LISASOFT = cpm68klisa_software.image

lisasoft:
	$(MAKE) LISA=1 build/lisa/PROTRK.BIN
	$(MAKE) $(LISASOFT)

$(LISASOFT): tools/mksoft.py tools/getsoft.py tools/cpmhd.py tools/mklisa.py $(DISK) \
             $(B)/RUN80.68K $(B)/EHBASIC.68K build/lisa/PROTRK.BIN
	python3 tools/mksoft.py --lisa $@.tmp.image
	mv $@.tmp.image $@

cpmhd: $(CPMHD)

# The test suite: TESTS.68K on a copy of the system disk.  tests/run.py
# runs it in izmac; see tests/README.md.
TESTDISK = build/tests.dsk

$(B)/TESTS.O: tests/tests.c $(B)/.tools
	cp $< $(B)/TESTS.C
	$(M68) CP68.68K TESTS.C TESTS.I
	$(M68) C068.68K TESTS.I TESTS.1 TESTS.2 TESTS.3
	$(M68) C168.68K TESTS.1 TESTS.2 TESTS.S
	$(M68) AS68.68K -l -u TESTS.S
	test -s $@

$(B)/TESTSA.O: tests/testsa.s $(B)/.tools
	cp $< $(B)/TESTSA.S
	$(M68) AS68.68K -l -u TESTSA.S
	test -s $@

$(B)/TESTS.68K: $(B)/TESTSA.O $(B)/TESTS.O $(B)/LAYOUTS.O
	rm -f $@
	$(M68) LO68.68K -r -o TESTS.68K TESTSA.O TESTS.O LAYOUTS.O CLIB
	test -s $@

$(TESTDISK): $(DISK) $(B)/TESTS.68K
	cp $(DISK) $@.tmp
	cd tools && cpmcp -f mac800 ../$@.tmp ../$(B)/TESTS.68K 0:TESTS.68K
	mv $@.tmp $@

# and a SCSI disk with three CP/M partitions, for C: to E:
TESTHD = build/tests.hda

$(TESTHD): tools/cpmhd.py
	rm -f $@.tmp
	python3 tools/cpmhd.py new $@.tmp 2 1 17
	printf 'CP/M on a SCSI disk\r\n\032' > $(B)/HDTEST.TXT
	python3 tools/cpmhd.py fill $@.tmp 0 $(B)/HDTEST.TXT
	mv $@.tmp $@

testdisk: $(TESTDISK) $(TESTHD)

# Building CP/M under CP/M: A: boots and holds DRI's C compiler, assembler
# and linker (the .REL files under .68K names, which the CCP finds and the
# loader relocates); B: holds the BIOS sources, MAKE.SUB and the
# libraries and the assembler's symbol file.  See
# tests/selfhost.py.
SELFA = build/self-a.dsk
SELFB = build/self-b.dsk
SELFTOOLS = $(DIST)/DISK4/CP68.REL $(DIST)/DISK5/C068.REL $(DIST)/DISK5/C168.REL \
            $(DIST)/DISK2/AS68.REL $(DIST)/DISK3/LO68.REL $(DIST)/DISK1/RELOC.REL \
            $(DIST)/DISK1/PIP.REL
SELFSRC = $(B)/BIOS.C $(B)/BIOSA.S $(B)/FONT.S $(B)/KEYS.S $(B)/VERSION.S tests/make.sub tests/selfdone.txt
SELFDATA = $(B)/AS68SYMB.DAT $(B)/CPMLIB $(B)/CLIB

$(SELFA): $(B)/BOOTTRK.BIN $(SELFTOOLS) $(B)/.tools
	rm -f $@.tmp
	cd tools && mkfs.cpm -f mac800 -b ../$(B)/BOOTTRK.BIN ../$@.tmp
	for f in $(SELFTOOLS); do n=$$(basename $$f .REL); \
	  (cd tools && cpmcp -f mac800 ../$@.tmp ../$$f 0:$$n.68K) || exit 1; \
	done
	truncate -s 819200 $@.tmp
	mv $@.tmp $@

# B: gets the system tracks too, as CP/M disks usually do; izmac also only
# puts a disk without Mac boot blocks in a drive once the Finder runs
$(SELFB): $(SELFSRC) $(SELFDATA) $(B)/BOOTTRK.BIN
	rm -f $@.tmp
	cd tools && mkfs.cpm -f mac800 -b ../$(B)/BOOTTRK.BIN ../$@.tmp
	cd tools && cpmcp -f mac800 -t ../$@.tmp $(addprefix ../,$(SELFSRC)) 0:
	cd tools && cpmcp -f mac800 ../$@.tmp $(addprefix ../,$(SELFDATA)) 0:
	truncate -s 819200 $@.tmp
	mv $@.tmp $@

selfdisks: $(SELFA) $(SELFB)

clean:
	rm -rf build/sys build/sys400 build/lisa build/font cpm68kmac_400.dsk cpm68klisa_floppy.dc42 cpm68klisa_profile.image $(ME) $(TE) $(MK) $(DISK) $(HD) $(CPMHD) $(SOFTHD) $(LISASOFT) $(TESTDISK) $(TESTHD) $(SELFA) $(SELFB)

.PHONY: all disk400 lisa lisasoft clean hddiskmaker cpmhd softhd testdisk selfdisks FORCE
# a target whose recipe fails is removed, so that a half-made file (LO68
# writes its output even when symbols are missing) is not taken as done
.DELETE_ON_ERROR:
