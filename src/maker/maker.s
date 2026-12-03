*	maker.s -- CP/M Disk Maker, a Macintosh application
*
*	Runs under the Mac OS (System 6, on the hard disk tools/mkhd.py
*	makes) and writes the CP/M-68K boot disk it carries in its data fork
*	to an 800K floppy: it waits for a disk, formats it double sided,
*	writes the image with the .Sony driver, reads it back to check it,
*	and ejects it.
*
*	The code is one CODE resource, position independent (tools/mkapp.py
*	refuses anything AS68 would relocate).  Its variables are below A5,
*	under the QuickDraw globals.  Toolbox traps are Pascal: they keep
*	D3-D7 and A2-A6.  File Manager and driver calls take a parameter
*	block in A0 and return the result in D0.
*
	.text
*
*	Traps
*
_Open	.equ	$A000
_Read	.equ	$A002
_Write	.equ	$A003
_Control .equ	$A004
_GetEOF	.equ	$A011
_UnmountVol .equ $A00E
_FlushEvents .equ $A032
_NewPtr	.equ	$A11E
_InitCursor .equ $A850
_InitGraf .equ	$A86E
_SetPort .equ	$A873
_DrawString .equ $A884
_MoveTo	.equ	$A893
_EraseRect .equ	$A8A3
_InitFonts .equ	$A8FE
_InitWindows .equ $A912
_NewWindow .equ	$A913
_BeginUpdate .equ $A922
_EndUpdate .equ	$A923
_InitMenus .equ	$A930
_GetNextEvent .equ $A970
_InitDialogs .equ $A97B
_SystemTask .equ $A9B4
_TEInit	.equ	$A9CC
_Pack7	.equ	$A9EE
_ExitToShell .equ $A9F4
*
CURAPNAME .equ	$910		* low memory: the name of this application
SONY	.equ	-5		* .Sony driver reference number
IMGSIZE	.equ	819200		* the CP/M disk image: an 800K floppy
CHUNK	.equ	16384		* written and checked this much at a time
*
*	Variables, at negative offsets from A5
*
G_PBF	.equ	-1024		* parameter block for the image file (64)
G_PBD	.equ	-960		* parameter block for the floppy driver (64)
G_EV	.equ	-896		* event record (16)
G_WIN	.equ	-880		* our window
G_BUF1	.equ	-876		* CHUNK bytes of the image
G_BUF2	.equ	-872		* CHUNK bytes read back from the floppy
G_DRIVE	.equ	-868		* drive with a disk in it, 0 for none (word)
G_FREF	.equ	-866		* reference number of the image, 0 if bad
G_S2A	.equ	-864		* status line: text,
G_S2N	.equ	-860		*   a number,
G_HASN	.equ	-856		*   whether there is one (word),
G_S2B	.equ	-854		*   more text,
G_S3	.equ	-850		*   and the line under it
G_OFF	.equ	-846		* where in the image (long)
G_RECT	.equ	-842		* a rectangle (8)
G_NUM	.equ	-834		* a number as a string (32)
*
*	Start: the Toolbox, two buffers, the window, the image
*
start:	pea	-4(a5)
	.dc.w	_InitGraf
	.dc.w	_InitFonts
	.dc.w	_InitWindows
	.dc.w	_InitMenus
	.dc.w	_TEInit
	clr.l	-(sp)
	.dc.w	_InitDialogs
	.dc.w	_InitCursor
	move.l	#$0000ffff,d0
	.dc.w	_FlushEvents
	clr.w	G_DRIVE(a5)
	clr.w	G_FREF(a5)
	move.l	#CHUNK,d0
	.dc.w	_NewPtr
	move.l	a0,G_BUF1(a5)
	move.l	#CHUNK,d0
	.dc.w	_NewPtr
	move.l	a0,G_BUF2(a5)
*
	clr.l	-(sp)		* NewWindow: the result
	clr.l	-(sp)		* storage: in the heap
	pea	wrect(pc)
	pea	wtitle(pc)
	move.b	#1,-(sp)	* visible
	move.w	#4,-(sp)	* noGrowDocProc
	move.l	#-1,-(sp)	* in front
	clr.b	-(sp)		* no close box
	clr.l	-(sp)		* refCon
	.dc.w	_NewWindow
	move.l	(sp),G_WIN(a5)
	.dc.w	_SetPort
	bsr	openimg
*
*	The event loop
*
loop:	.dc.w	_SystemTask
	clr.w	-(sp)
	move.w	#$ffff,-(sp)	* every event
	pea	G_EV(a5)
	.dc.w	_GetNextEvent
	move.b	(sp)+,d0
	beq	loop
	move.w	G_EV(a5),d0	* what
	cmp.w	#3,d0		* keyDown
	beq	dokey
	cmp.w	#6,d0		* updateEvt
	beq	doupd
	cmp.w	#7,d0		* diskEvt
	beq	dodisk
	bra	loop
*
doupd:	move.l	G_WIN(a5),-(sp)
	.dc.w	_BeginUpdate
	bsr	redraw
	move.l	G_WIN(a5),-(sp)
	.dc.w	_EndUpdate
	bra	loop
*
*	A disk went in: GetNextEvent has tried to mount it.  The message
*	has the drive number in its low word.
*
dodisk:	move.w	G_EV+4(a5),d0
	cmp.w	#1,d0		* the two floppy drives only
	blt	loop
	cmp.w	#2,d0
	bgt	loop
	move.w	d0,G_DRIVE(a5)
	tst.w	G_FREF(a5)
	beq	dodisk2
	lea	s_disk(pc),a0
	moveq	#0,d0
	move.w	G_DRIVE(a5),d0
	moveq	#1,d1
	lea	s_dot(pc),a1
	lea	s_ask(pc),a2
	bsr	setst
	bra	loop
dodisk2: bsr	eject		* no image to write: give it back
	bra	loop
*
*	Keys: Return or Enter writes, E ejects, Command-Q quits
*
dokey:	move.b	G_EV+5(a5),d0	* the character
	btst	#0,G_EV+14(a5)	* the Command key
	bne	docmd
	cmp.b	#13,d0
	beq	write
	cmp.b	#3,d0
	beq	write
	cmp.b	#'e',d0
	beq	doej
	cmp.b	#'E',d0
	beq	doej
	bra	loop
docmd:	cmp.b	#'q',d0
	beq	quit
	cmp.b	#'Q',d0
	beq	quit
	bra	loop
doej:	tst.w	G_DRIVE(a5)
	beq	loop
	bsr	eject
	bsr	waitst
	bra	loop
quit:	.dc.w	_ExitToShell
*
*	Format, write, check, eject
*
write:	tst.w	G_DRIVE(a5)
	beq	loop
	tst.w	G_FREF(a5)
	beq	loop
	bsr	unmount
	lea	s_fmt(pc),a0
	bsr	busyst
	lea	G_PBD(a5),a0
	bsr	clrpb
	move.w	G_DRIVE(a5),22(a0)	* ioVRefNum: the drive
	move.w	#SONY,24(a0)		* ioRefNum
	move.w	#6,26(a0)		* csCode: format
	move.w	#2,28(a0)		* csParam: double sided
	.dc.w	_Control
	tst.w	d0
	lea	e_fmt(pc),a1
	bne	fail
*
	clr.l	G_OFF(a5)
wloop:	lea	s_wr(pc),a0
	bsr	progst
	bsr	readimg
	lea	e_img(pc),a1
	bne	fail
	move.l	G_BUF1(a5),a1
	moveq	#1,d1
	bsr	diskio
	lea	e_wr(pc),a1
	bne	fail
	add.l	#CHUNK,G_OFF(a5)
	cmp.l	#IMGSIZE,G_OFF(a5)
	blt	wloop
*
	clr.l	G_OFF(a5)
vloop:	lea	s_ver(pc),a0
	bsr	progst
	bsr	readimg
	lea	e_img(pc),a1
	bne	fail
	move.l	G_BUF2(a5),a1
	moveq	#0,d1
	bsr	diskio
	lea	e_rd(pc),a1
	bne	fail
	move.l	G_BUF1(a5),a0
	move.l	G_BUF2(a5),a1
	move.w	#CHUNK/4-1,d0
vcmp:	cmpm.l	(a0)+,(a1)+
	dbne	d0,vcmp
	beq	vnext
	moveq	#0,d0
	lea	e_ver(pc),a1
	bra	fail
vnext:	add.l	#CHUNK,G_OFF(a5)
	cmp.l	#IMGSIZE,G_OFF(a5)
	blt	vloop
*
	bsr	eject
	lea	s_done(pc),a0
	moveq	#0,d1
	lea	s_none(pc),a1
	lea	s_more(pc),a2
	bsr	setst
	bra	loop
*
*	fail: D0 the error, A1 what was being done
*
fail:	move.l	a1,-(sp)
	ext.l	d0
	move.l	d0,-(sp)
	bsr	eject
	move.l	(sp)+,d0
	move.l	(sp)+,a1
	lea	s_err(pc),a0
	moveq	#1,d1
	lea	s_ejd(pc),a2
	bsr	setst
	bra	loop
*
*	The image: this application's data fork
*
openimg: lea	G_PBF(a5),a0
	bsr	clrpb
	move.l	#CURAPNAME,18(a0)	* ioNamePtr
	move.b	#1,27(a0)		* ioPermssn: read
	.dc.w	_Open
	tst.w	d0
	bne	oierr
	lea	G_PBF(a5),a0
	move.w	24(a0),G_FREF(a5)
	.dc.w	_GetEOF
	tst.w	d0
	bne	oierr
	lea	G_PBF(a5),a0
	cmp.l	#IMGSIZE,28(a0)		* ioMisc: the length
	beq	waitst
	moveq	#0,d0
oierr:	clr.w	G_FREF(a5)
	ext.l	d0
	lea	s_bad(pc),a0
	moveq	#1,d1
	lea	s_none(pc),a1
	lea	s_none(pc),a2
	bra	setst
*
*	readimg: CHUNK bytes of the image at G_OFF into BUF1; D0 the result
*
readimg: lea	G_PBF(a5),a0
	move.l	G_BUF1(a5),32(a0)	* ioBuffer
	move.l	#CHUNK,36(a0)		* ioReqCount
	move.w	#1,44(a0)		* ioPosMode: fsFromStart
	move.l	G_OFF(a5),46(a0)	* ioPosOffset
	.dc.w	_Read
	tst.w	d0
	rts
*
*	diskio: CHUNK bytes at G_OFF of the floppy, from or to A1; D1 0 to
*	read, 1 to write; D0 the result
*
diskio:	lea	G_PBD(a5),a0
	bsr	clrpb
	move.w	G_DRIVE(a5),22(a0)
	move.w	#SONY,24(a0)
	move.l	a1,32(a0)
	move.l	#CHUNK,36(a0)
	move.w	#1,44(a0)
	move.l	G_OFF(a5),46(a0)
	tst.w	d1
	bne	diskw
	.dc.w	_Read
	tst.w	d0
	rts
diskw:	.dc.w	_Write
	tst.w	d0
	rts
*
*	unmount: let go of the disk, if the Mac OS mounted it
*
unmount: lea	G_PBD(a5),a0
	bsr	clrpb
	move.w	G_DRIVE(a5),22(a0)
	.dc.w	_UnmountVol
	rts
*
*	eject: unmount and eject the disk, if there is one
*
eject:	tst.w	G_DRIVE(a5)
	beq	ej9
	bsr	unmount
	lea	G_PBD(a5),a0
	bsr	clrpb
	move.w	G_DRIVE(a5),22(a0)
	move.w	#SONY,24(a0)
	move.w	#7,26(a0)		* csCode: eject
	.dc.w	_Control
	clr.w	G_DRIVE(a5)
ej9:	rts
*
*	clrpb: clear the 64 bytes at A0
*
clrpb:	movem.l	d0/a0,-(sp)
	moveq	#31,d0
clrpb1:	clr.w	(a0)+
	dbra	d0,clrpb1
	movem.l	(sp)+,d0/a0
	rts
*
*	The window: two lines that say what this is, the status in two
*	more, and how to quit
*
redraw:	moveq	#0,d1
	bsr	lineat
	lea	s_l0(pc),a0
	bsr	str
	moveq	#1,d1
	bsr	lineat
	lea	s_l1(pc),a0
	bsr	str
	bsr	drstat
	moveq	#6,d1
	bsr	lineat
	lea	s_quit(pc),a0
	bra	str
*
drstat:	moveq	#3,d1
	bsr	lineat
	move.l	G_S2A(a5),a0
	bsr	str
	tst.w	G_HASN(a5)
	beq	drst1
	move.l	G_S2N(a5),d0
	lea	G_NUM(a5),a0
	clr.w	-(sp)			* NumToString
	.dc.w	_Pack7
	lea	G_NUM(a5),a0
	bsr	str
drst1:	move.l	G_S2B(a5),a0
	bsr	str
	moveq	#4,d1
	bsr	lineat
	move.l	G_S3(a5),a0
	bra	str
*
*	setst: the status is A0, the number D0 if D1 is not 0, A1; A2 under
*
setst:	move.l	a0,G_S2A(a5)
	move.l	d0,G_S2N(a5)
	move.w	d1,G_HASN(a5)
	move.l	a1,G_S2B(a5)
	move.l	a2,G_S3(a5)
	bra	drstat
*
waitst:	lea	s_wait(pc),a0
	moveq	#0,d1
	lea	s_none(pc),a1
	lea	s_none(pc),a2
	bra	setst
*
busyst:	moveq	#0,d1
	lea	s_none(pc),a1
	lea	s_pls(pc),a2
	bra	setst
*
*	progst: "A0 nK of 800K", n from G_OFF
*
progst:	move.l	G_OFF(a5),d0
	moveq	#10,d1
	lsr.l	d1,d0
	moveq	#1,d1
	lea	s_of(pc),a1
	lea	s_pls(pc),a2
	bra	setst
*
*	lineat: erase line D1 of the window and put the pen at its start
*
lineat:	movem.l	d3-d4,-(sp)
	move.w	d1,d4
	mulu	#18,d4
	add.w	#22,d4			* the baseline
	lea	G_RECT(a5),a1
	move.w	d4,d3
	sub.w	#14,d3
	move.w	d3,(a1)			* top
	clr.w	2(a1)			* left
	move.w	d4,d3
	addq.w	#5,d3
	move.w	d3,4(a1)		* bottom
	move.w	#400,6(a1)		* right
	pea	G_RECT(a5)
	.dc.w	_EraseRect
	move.w	#16,-(sp)
	move.w	d4,-(sp)
	.dc.w	_MoveTo
	movem.l	(sp)+,d3-d4
	rts
*
*	str: draw the Pascal string at A0 at the pen
*
str:	move.l	a0,-(sp)
	.dc.w	_DrawString
	rts
*
*	Constants
*
wrect:	.dc.w	90,56,250,456		* top, left, bottom, right
wtitle:	.dc.b	15,'CP/M Disk Maker'
s_l0:	.dc.b	45,'This writes a CP/M-68K boot disk on a floppy.'
s_l1:	.dc.b	48,'Insert an 800K disk: everything on it is erased.'
s_quit:	.dc.b	16,'Command-Q quits.'
s_none:	.dc.b	0
s_wait:	.dc.b	21,'Waiting for a disk...'
s_disk:	.dc.b	25,'There is a disk in drive '
s_dot:	.dc.b	1,'.'
s_ask:	.dc.b	46,'Return erases it and writes CP/M, E ejects it.'
s_fmt:	.dc.b	13,'Formatting...'
s_wr:	.dc.b	9,'Writing: '
s_ver:	.dc.b	11,'Verifying: '
s_of:	.dc.b	9,'K of 800K'
s_pls:	.dc.b	12,'Please wait.'
s_done:	.dc.b	45,'Done: the CP/M disk is ready and was ejected.'
s_more:	.dc.b	37,'Insert another disk to make one more.'
s_err:	.dc.b	6,'Error '
s_ejd:	.dc.b	26,'The disk has been ejected.'
s_bad:	.dc.b	44,'The CP/M disk image in this program is bad: '
e_fmt:	.dc.b	17,' while formatting'
e_wr:	.dc.b	14,' while writing'
e_rd:	.dc.b	22,' while reading it back'
e_ver:	.dc.b	33,': the disk reads back differently'
e_img:	.dc.b	29,' while reading the disk image'
	.even
	.end
