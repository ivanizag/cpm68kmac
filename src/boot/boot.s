*	boot.s -- Macintosh Plus boot blocks for CP/M-68K
*
*	The Plus ROM reads blocks 0-1 of the disk to (A6), checks for 'LK'
*	and, if the high byte of bbVersion is $44, calls JSR 2(A6) before
*	mounting any volume.  We never return: load CP/M with the ROM's own
*	disk driver and jump into it.  The 64K ROM of the 128K and the 512K
*	always calls the boot blocks, at the same entry.
*
*	On a 128K, CP/M goes where the ROM put these blocks ($10000) and its
*	stack ($FC00), so first the stack moves below where CP/M goes and
*	these blocks are copied under it, and run from there.
*
*	When CP/M would not fit under the screen there is not enough memory:
*	the boot blocks say so and stop.  It has to be checked: with 512K the
*	memory repeats, so CP/M loads at $E8000 and even starts, with a TPA
*	that runs over the low memory of the Mac.
*
*	sysbase, syslen, bssadr and bsslen are patched by tools/mkdisk.py,
*	which also adds the message at msg.
*
	.text
bb:	.dc.w	$4c4b		* bbID 'LK'
	bra.w	start		* bbEntry, called by the ROM
	.dc.w	$4418		* bbVersion: $44 = run this code
	.ds.b	$96-8		* rest of the Mac boot block header
sysbase: .dc.l	0		* load (and entry) address of CPM.SYS
syslen:	.dc.l	0		* bytes to read, multiple of 512
bssadr:	.dc.l	0		* bss of CP/M, cleared here
bsslen:	.dc.l	0		* its length in longs
*
start:	move.l	bsslen(pc),d0
	lsl.l	#2,d0
	add.l	bssadr(pc),d0	* the end of CP/M
	cmp.l	$824,d0		* ScrnBase, near the top of the memory
	bhi	nomem
	move.l	sysbase(pc),a1
	sub.w	#1024,a1	* the copy, right under CP/M
	move.l	a1,a7		* and the stack under the copy
	lea	bb(pc),a0
	move.w	#255,d0
copy:	move.l	(a0)+,(a1)+
	dbra	d0,copy
	lea	go(pc),a0	* go on in the copy
	lea	bb(pc),a1
	sub.l	a1,a0
	add.l	a7,a0
	jmp	(a0)
go:	lea	pb(pc),a0	* our parameter block, zeroed
	move.w	$210,22(a0)	* ioVRefNum = BootDrive
	move.w	$b34,24(a0)	* ioRefNum  = driver the ROM booted with
	tst.w	$28e		* ROM85: negative on the 64K ROM, which has
	bpl	read		* no $B34; only the .Sony driver boots it
	move.w	#-5,24(a0)
read:	move.l	sysbase(pc),32(a0)	* ioBuffer
	move.l	syslen(pc),36(a0)	* ioReqCount
	move.w	#1,44(a0)	* ioPosMode = fsFromStart
	move.l	#1024,46(a0)	* ioPosOffset: right after the boot blocks
	.dc.w	$a002		* _Read
	tst.w	d0
	bne	fail
	move.l	bssadr(pc),a0
	move.l	bsslen(pc),d0
	bra	clrnext
clr:	clr.l	(a0)+
clrnext: subq.l	#1,d0
	bpl	clr
	move.l	sysbase(pc),a0
	move.l	a0,a7		* supervisor stack grows down below CP/M
	jmp	(a0)		* CPMLIB entry: calls _init, then the CCP
*
fail:	move.w	d0,d7		* leave the error in D7 for the debugger
hang:	bra	hang
*
*	Not enough memory: clear the screen and draw the message, in the
*	place and the font of the console
*
nomem:	move.l	$824,a1
	move.l	a1,a0
	move.w	#5471,d0	* 342 lines of 64 bytes, in longs
wipe:	clr.l	(a0)+
	dbra	d0,wipe
	lea	msg(pc),a2
	add.w	(a2)+,a1	* a1 -> the first line of text
	move.w	(a2)+,d4	* rows of a glyph
	move.w	(a2)+,d5	* bytes from a line of text to the next
	move.w	(a2)+,d6	* bytes of glyphs, from a2 on
	lea	0(a2,d6.w),a3	* a3 -> the text, as glyph numbers
line:	move.w	#16,d3		* x, in pixels
char:	clr.w	d0
	move.b	(a3)+,d0
	bmi	eol
	mulu	d4,d0
	lea	0(a2,d0.w),a4	* a4 -> the glyph
	move.w	d3,d1
	lsr.w	#4,d1
	add.w	d1,d1
	lea	0(a1,d1.w),a5	* a5 -> the word of the screen it starts in
	move.w	d3,d2
	and.w	#15,d2		* and the bit
	move.w	d4,d7
	subq.w	#1,d7
row:	clr.l	d0
	move.b	(a4)+,d0
	ror.l	#8,d0
	lsr.l	d2,d0
	or.l	d0,(a5)
	lea	64(a5),a5
	dbra	d7,row
	addq.w	#6,d3
	bra	char
eol:	add.w	d5,a1
	cmp.b	#$ff,-1(a3)	* $FF ends a line, $FE the message
	beq	line
	bra	hang
*
	.even
pb:	.ds.b	50		* ParamBlockRec (ioParam)
*	the message, added by tools/mkdisk.py: this has to be the last
msg:	.ds.w	0
	.end
