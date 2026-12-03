*	boot.s -- Macintosh Plus boot blocks for CP/M-68K
*
*	The Plus ROM reads blocks 0-1 of the disk to (A6), checks for 'LK'
*	and, if the high byte of bbVersion is $44, calls JSR 2(A6) before
*	mounting any volume.  We never return: load CP/M with the ROM's own
*	disk driver and jump into it.
*
*	sysbase, syslen, bssadr and bsslen are patched by tools/mkdisk.py.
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
start:	lea	pb(pc),a0	* our parameter block, zeroed
	move.w	$210,22(a0)	* ioVRefNum = BootDrive
	move.w	$b34,24(a0)	* ioRefNum  = driver the ROM booted with
	move.l	sysbase(pc),32(a0)	* ioBuffer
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
	.even
pb:	.ds.b	50		* ParamBlockRec (ioParam)
	.end
