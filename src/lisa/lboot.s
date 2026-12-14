*	lboot.s -- Lisa 2 boot block for CP/M-68K
*
*	The Lisa boot ROM reads the first block of the diskette, sector 0
*	of track 0, to $20000, and jumps there if the file id of its tag is
*	$AAAA.  This block loads CP/M from the blocks that follow, with the
*	ROM's own sector read (TWGREAD, in its jump table), and jumps to it.
*
*	CP/M goes low in memory, from sysbase, and may reach past $20000:
*	first this block copies itself under CP/M, with the stack under it,
*	and goes on from there.
*
*	sysbase, syslen, bssadr and bsslen are patched by tools/mklisa.py.
*
	.text
bb:	bra	start		* a short branch: the parameters at 2
sysbase: .dc.l	0		* load (and entry) address of CPM.SYS
syslen:	.dc.l	0		* bytes to read, multiple of 512
bssadr:	.dc.l	0		* bss of CP/M, cleared here
bsslen:	.dc.l	0		* its length in longs
*
twgread	.equ	$fe0094		* the ROM's TWGREAD, in its jump table
diskmem	.equ	$fcc001		* the floppy controller's shared memory
*
start:	move	#$2700,sr	* nothing comes in while we load
	move.l	sysbase(pc),a1
	sub.w	#512,a1		* the copy, right under CP/M
	move.l	a1,a7		* and the stack under the copy
	lea	bb(pc),a0
	move.w	#127,d0
copy:	move.l	(a0)+,(a1)+
	dbra	d0,copy
	lea	go(pc),a0	* go on in the copy
	lea	bb(pc),a1
	sub.l	a1,a0
	add.l	a7,a0
	jmp	(a0)
*
*	D4 = blocks left, D5 = track, D6 = sector, D7 = sectors in the track
*	A5 = where the next block goes
*
go:	move.l	sysbase(pc),a5
	move.l	syslen(pc),d4
	lsr.l	#8,d4
	lsr.l	#1,d4		* blocks
	clr.l	d5		* track 0
	moveq	#1,d6		* sector 1: right after this block
	moveq	#12,d7		* tracks 0-15 have 12 sectors
next:	tst.l	d4
	beq	loaded
	cmp.w	d7,d6
	bcs	rd
	clr.w	d6		* the next track
	addq.w	#1,d5
	move.w	d5,d0
	lsr.w	#4,d0		* its zone: 16 tracks each
	moveq	#12,d7
	sub.w	d0,d7		* 12, 11, 10, 9 or 8 sectors
rd:	moveq	#3,d3		* tries
rd1:	lea	diskmem,a0
	lea	tag(pc),a1
	move.l	a5,a2
	move.l	#$80000000,d1	* the Sony, side 0
	move.w	d6,d0
	lsl.w	#8,d0
	or.w	d5,d0		* sector, track
	move.w	d0,d1
	clr.l	d0		* speed
	move.l	#$c00000,d2	* timeout
	jsr	twgread
	bcc	rd2
	subq.w	#1,d3
	bne	rd1
	bra	fail
rd2:	add.l	#512,a5
	addq.w	#1,d6
	subq.l	#1,d4
	bra	next
*
loaded:	move.l	bssadr(pc),a0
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
tag:	.ds.b	12		* the tags of the sectors read
	.end
