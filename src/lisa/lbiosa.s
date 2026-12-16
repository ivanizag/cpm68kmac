*	lbiosa.s -- CP/M-68K BIOS for the Lisa 2: assembly part
*
*	The entry point the BDOS reaches through TRAP #3, the startup hook
*	_init that CPMLIB calls, the keyboard interrupt, the floppy and
*	ProFile drivers and the beep.  Nothing of the Lisa boot ROM is used
*	after the boot but its beep.
*
	.text
	.globl	_init
	.globl	_wboot
	.globl	_ccp
	.globl	_cbios
	.globl	_biosinit
	.globl	_cpmbase
	.globl	cpm
*
trap3	.equ	$8c
lvl2	.equ	$68		* level 2 autovector: the keyboard VIA
via1	.equ	$fcdd81		* the VIA of the keyboard COPS
ifr1	.equ	$1a		*   its interrupt flags: bit 1 CA1, a byte
ora1	.equ	$2		*   port A, the byte, read clears CA1
*
*	_init: called by CPMLIB's entry point, before the CCP starts.
*	Returns the default drive/user in D0 (0 = A:, user 0): C:, the
*	first partition of the ProFile, when CP/M started from it.
*
	.globl	_bootdk
_init:	lea	entry,a0
	move.l	a0,trap3
	lea	kbdint,a0
	move.l	a0,lvl2
	move	#$2100,sr	* supervisor; the keyboard in, not level 1
	jsr	_biosinit
	clr.l	d0
	move.w	_bootdk,d0
	rts
*
_wboot:	clr.l	d0
	jmp	_ccp
*
*	TRAP #3: D0.W = function, D1.L and D2.L = parameters
*
entry:	move.l	d2,-(a7)
	move.l	d1,-(a7)
	move.w	d0,-(a7)
	jsr	_cbios
	add	#10,a7
	rte
*
*	The keyboard: what the COPS sends, keys, the mouse and the rest, goes
*	into a queue of KQSIZE bytes for the C part to take (kbdget).  The
*	COPS does not wait: a byte it sends is gone when the next one comes.
*
KQSIZE	.equ	128
kbdint:	movem.l	d0-d1/a0-a1,-(a7)
	lea	via1,a0
ki1:	btst	#1,ifr1(a0)
	beq	ki9
	move.b	ora1(a0),d0
	move.w	kqin,d1
	lea	kq,a1
	move.b	d0,0(a1,d1.w)
	addq.w	#1,d1
	and.w	#KQSIZE-1,d1
	cmp.w	kqout,d1
	beq	ki1		* full: the byte is lost
	move.w	d1,kqin
	bra	ki1
ki9:	movem.l	(a7)+,d0-d1/a0-a1
	rte
*
*	kbdget(): the next byte from the COPS, or -1 if there is none
*
	.globl	_kbdget
_kbdget: move.w	kqout,d1
	cmp.w	kqin,d1
	beq	kg9
	lea	kq,a0
	clr.l	d0
	move.b	0(a0,d1.w),d0
	addq.w	#1,d1
	and.w	#KQSIZE-1,d1
	move.w	d1,kqout
	rts
kg9:	moveq	#-1,d0
	rts
*
*	fdrw(fn, trksec, buf, fileid): read (fn 0) or write (fn 1) a sector
*	of the Sony, through the floppy controller's shared memory, as the
*	boot ROM's TWGREAD does.  trksec is side << 16 | sector << 8 |
*	track.  A write gives the sector a tag with the file id fileid,
*	which is $AAAA on the boot block, and 0 on the others.  Returns 0,
*	or the controller's error, or $27 for a timeout.  The keyboard
*	interrupt stays on: it does not touch the controller.
*
	.globl	_fdrw
diskmem	.equ	$fcc001
via2	.equ	$fcd901		* the parallel port VIA: DSKDIAG
cmd	.equ	2		* offsets into the shared memory: the function,
drv	.equ	4		*   drive, side, sector, track (one movep.l),
speed	.equ	12		*   speed,
stat	.equ	16		*   status,
diskin	.equ	$40		*   $FF while a diskette is clamped,
dskbuf	.equ	$3e8		*   the tag (12 bytes) and the data
dskdata	.equ	$400
*
_fdrw:	movem.l	d1-d7/a0-a4,-(a7)
	lea	52(a7),a4	* the arguments, past 12 registers and the return
	lea	diskmem,a0
	bsr	chkfdir
	bcs	fdto
	move.l	(a4),d0
	beq	fd2
	move.l	8(a4),a2	* a write: the tag and the data in first
	lea	dskbuf(a0),a1
	clr.l	d3
	movep.l	d3,0(a1)	* tag bytes 0-3
	move.w	14(a4),d3	* file id, in bytes 4-5
	swap	d3
	movep.l	d3,8(a1)
	clr.l	d3
	movep.l	d3,16(a1)	* bytes 8-11
	lea	dskdata(a0),a1
	move.w	#127,d2
fd1:	move.l	(a2)+,d3
	movep.l	d3,0(a1)
	addq.w	#8,a1
	dbra	d2,fd1
fd2:	move.l	4(a4),d1
	or.l	#$80000000,d1	* drive $80: the Sony of the Lisa 2
	movep.l	d1,drv(a0)
	clr.b	speed(a0)
	move.b	3(a4),cmd(a0)	* 0 read, 1 write
	move.b	#$81,(a0)	* go
	move.l	#$c00000,d2
	bsr	chkfin
	bcs	fdto
	clr.l	d4
	move.b	stat(a0),d4
	move.b	#$cc,cmd(a0)	* clear the interrupt bits of the function
	move.b	#$85,(a0)
	bsr	cmdchk
	bcs	fdto
	tst.b	d4
	bne	fdout
	tst.l	(a4)
	bne	fdout
	move.l	8(a4),a2	* a read: the data out
	lea	dskdata(a0),a1
	move.w	#127,d2
fd3:	movep.l	0(a1),d3
	move.l	d3,(a2)+
	addq.w	#8,a1
	dbra	d2,fd3
	bra	fdout
fdto:	moveq	#$27,d4
fdout:	move.l	d4,d0
	movem.l	(a7)+,d1-d7/a0-a4
	rts
*
*	fdinit(): the controller set for the Sony, as the ROM does before it
*	starts from a diskette: its interrupts enabled for the drive (mask
*	$80, command $86), FDIR an input and cleared.  Needed when the ROM
*	started from the ProFile.  Returns as fdrw.
*
	.globl	_fdinit
_fdinit: movem.l	d1-d7/a0-a4,-(a7)
	lea	diskmem,a0
	move.b	#$80,cmd(a0)	* the Sony (drive 2)
	move.b	#$86,(a0)	* enable its interrupts
	bsr	cmdchk
	bcs	fdto
	lea	via1,a3
	bclr	#4,4(a3)	* FDIR, bit 4 of port B, an input
	bsr	clrfdir
	bcs	fdto
	clr.l	d4
	bra	fdout
*
*	fdcmd(fn): an other function of the controller, for the drive $80:
*	2 ejects.  Returns as fdrw.
*
	.globl	_fdcmd
_fdcmd:	movem.l	d1-d7/a0-a4,-(a7)
	lea	diskmem,a0
	bsr	chkfdir
	bcs	fdto
	move.b	#$80,drv(a0)	* the drive byte, alone
	move.b	55(a7),cmd(a0)
	move.b	#$81,(a0)
	move.l	#$180000,d2	* the ROM's EJCTTIME
	bsr	chkfin
	bcs	fdto
	clr.l	d4
	move.b	stat(a0),d4
	move.b	#$cc,cmd(a0)
	move.b	#$85,(a0)
	bsr	cmdchk
	bcs	fdto
	bra	fdout
*
*	the boot ROM's CMDCHK, CHKFIN, CLRFDIR and CHKFDIR: A0 the shared
*	memory; carry set on a timeout
*
cmdchk:	movem.l	d3/a3,-(a7)	* wait for the controller to take a command
	move.l	#$120000,d3
	lea	via2,a3
	and.b	#$bf,$10(a3)	* DSKDIAG an input
cc1:	tst.b	(a0)
	beq	cc2
cc3:	btst	#6,(a3)		* DSKDIAG: the controller is there
	bne	cc4
	subq.l	#1,d3
	bne	cc3
	bra	cc5
cc4:	subq.l	#1,d3
	bne	cc1
cc5:	movem.l	(a7)+,d3/a3
	ori	#1,ccr
	rts
cc2:	movem.l	(a7)+,d3/a3
	andi	#$fe,ccr
	rts
*
chkfin:	move.l	d2,d3		* wait for FDIR, D2 times at most
	lea	via1,a3
cf1:	btst	#4,(a3)
	bne	cf2
	subq.l	#1,d3
	bne	cf1
	ori	#1,ccr
	rts
cf2:	andi	#$fe,ccr
	rts
*
clrfdir: move.b	#$ff,cmd(a0)	* clear the interrupt bits
	move.b	#$85,(a0)
	bsr	cmdchk
	bcs	cl9
	lea	via1,a3
	move.w	#2500,d3
cl1:	btst	#4,(a3)
	beq	cl2
	subq.w	#1,d3
	bne	cl1
	ori	#1,ccr
cl9:	rts
cl2:	andi	#$fe,ccr
	rts
*
chkfdir: lea	via1,a3		* FDIR up from something before: clear it
	btst	#4,(a3)
	beq	ck1
	bra	clrfdir
ck1:	andi	#$fe,ccr
	rts
*
*	fdin(): 1 if there is a diskette in the Sony, 0 if not
*
	.globl	_fdin
_fdin:	clr.l	d0
	lea	diskmem,a0
	tst.b	diskin(a0)
	beq	fi1
	moveq	#1,d0
fi1:	rts
*
*	prorw(fn, block, buf, fileid): read (fn 0) or write (fn 1) a block
*	of the ProFile on the built-in parallel port.  The handshake is the
*	boot ROM's (PROREAD), which only reads; a write is the same
*	conversation with the tag and data going the other way:
*
*	1. CMD low: the drive replies $01, the Lisa answers $55, CMD high;
*	   then the six bytes of the command: fn, the block in three, the
*	   retry count and the sparing threshold.
*	2. CMD low: the drive replies fn+2, $55, and it is busy until the
*	   block is read, or it is ready to take the one to write.
*	3. A read: four status bytes, the 20 of the tag, the 512 of the data.
*	   A write: the Lisa sends the tag and the data; CMD low, the drive
*	   replies $06, $55, it is busy writing, then four status bytes.
*
*	A write gives the block a tag with the file id fileid, in bytes 4-5
*	as on the diskette.  The tag of a read goes to _protag.  Returns 0,
*	or the ROM's error codes: $50 no drive, $51 the drive stays busy,
*	$52 a wrong reply, $53 an error in the status (in _prostat), $55 a
*	timeout.  Interrupts are off meanwhile, as in the ROM.
*
	.globl	_prorw
	.globl	_protag
	.globl	_prostat
orb2	.equ	$0		* the parallel port VIA (via2): port B,
ora2	.equ	$8		*   port A with the strobe (CA2 pulse),
ddrb2	.equ	$10		*   their directions,
ddra2	.equ	$18
pcr2	.equ	$60		*   the control register,
porta2	.equ	$78		*   port A without the strobe
orb1	.equ	$0		* via1: bit 7 resets the ProFile
ddrb1	.equ	$4
OCD	.equ	0		* port B of via2: low with a drive on the cable,
BSY	.equ	1		*   low while it is busy
STATMSK	.equ	$c140c000	* the status bits that are errors (the ROM's)
*
_prorw:	movem.l	d1-d7/a0-a4,-(a7)
	lea	52(a7),a4	* the arguments, past 12 registers and the return
	move	sr,-(a7)
	ori	#$0700,sr
	bsr	proinit
	beq	pr1
	moveq	#$50,d0		* no drive
	bra	prx
pr1:	move.l	#$1200000,d4	* busy for some 3 minutes after power-up
	bsr	wfnbsy1
	tst.b	d0
	beq	pr2
	moveq	#$51,d0
	bra	prx
pr2:	bsr	strtcmd		* the command, retried as the ROM does
	bcc	pr3
	bsr	wfnbsy
	bsr	strtcmd
	bcc	pr3
	bsr	docres
	bsr	wfnbsy
	bsr	strtcmd
	bcs	prx
pr3:	tst.l	(a4)
	bne	prwr
	bsr	getstat		* a read: status, tag, data
	lea	_protag,a1
	moveq	#19,d1
pr4:	move.b	ora2(a0),(a1)+
	dbra	d1,pr4
	move.l	8(a4),a1
	move.w	#127,d1
pr5:	move.b	ora2(a0),(a1)+
	move.b	ora2(a0),(a1)+
	move.b	ora2(a0),(a1)+
	move.b	ora2(a0),(a1)+
	dbra	d1,pr5
	bra	prst
prwr:	and.b	#$f7,orb2(a0)	* a write: dir=out
	move.b	#$ff,ddra2(a0)
	clr.l	d3		* (not clr: it reads first, a strobe)
	move.b	d3,ora2(a0)	* the tag: bytes 0-3,
	move.b	d3,ora2(a0)
	move.b	d3,ora2(a0)
	move.b	d3,ora2(a0)
	move.b	14(a4),ora2(a0)	* the file id,
	move.b	15(a4),ora2(a0)
	moveq	#13,d1		* and 14 more
pr6:	move.b	d3,ora2(a0)
	dbra	d1,pr6
	move.l	8(a4),a1
	move.w	#127,d1
pr7:	move.b	(a1)+,ora2(a0)
	move.b	(a1)+,ora2(a0)
	move.b	(a1)+,ora2(a0)
	move.b	(a1)+,ora2(a0)
	dbra	d1,pr7
	or.b	#$08,orb2(a0)	* dir=in
	move.b	#0,ddra2(a0)
	moveq	#6,d2		* the drive writes it
	bsr	findd2
	bcs	prx
	bsr	getstat
prst:	move.l	_prostat,d0
	and.l	#STATMSK,d0
	beq	prx
	moveq	#$53,d0
prx:	move	(a7)+,sr
	movem.l	(a7)+,d1-d7/a0-a4
	rts
*
*	the parallel port set for the ProFile, as the ROM's PROINIT: A0
*	the VIA, Z set if a drive is on the cable
*
proinit: clr.l	d0
	lea	via1,a3
	or.b	#$a0,orb1(a3)	* ProFile reset and parity reset, high,
	or.b	#$a0,ddrb1(a3)	*   outputs
	lea	via2,a0
	and.b	#$7b,pcr2(a0)	* CA2 pulse mode, CA1 positive edge
	or.b	#$6b,pcr2(a0)
	move.b	#0,ddra2(a0)	* port A in
	or.b	#$18,orb2(a0)	* dir=in, cmd=false,
	and.b	#$fb,orb2(a0)	*   enable=true
	and.b	#$fc,ddrb2(a0)	* port B: 0, 1 in; 2, 3, 4 out
	or.b	#$1c,ddrb2(a0)
	btst	#OCD,orb2(a0)
	rts
*
*	the command: in sync ($01), the six bytes, then its reply, fn+2.
*	Carry set on an error, in D0.
*
strtcmd: lea	cmdbuf,a3
	move.l	4(a4),(a3)	* the block,
	move.b	3(a4),(a3)	*   with fn over its top byte
	move.b	#10,4(a3)	* retries
	move.b	#3,5(a3)	* sparing threshold
	moveq	#1,d2		* find state 01
	bsr	findd2
	bcc	sc2
	cmp.b	#$55,d0		* a timeout: give up
	beq	sc9
	clr.l	d0
	bsr	wfnbsy3
	tst.b	d0
	bne	sc9
	moveq	#1,d2
	bsr	findd2
	bcs	sc8
sc2:	and.b	#$f7,orb2(a0)	* dir=out
	move.b	#$ff,ddra2(a0)
	moveq	#5,d1
sc3:	move.b	(a3)+,ora2(a0)
	dbra	d1,sc3
	or.b	#$08,orb2(a0)	* dir=in
	move.b	#0,ddra2(a0)
	move.l	(a4),d2
	addq.l	#2,d2		* read 2, write 3
	bra	findd2
sc9:	ori	#1,ccr
sc8:	rts
*
*	the four status bytes, to _prostat
*
getstat: lea	_prostat,a3
	move.b	ora2(a0),(a3)+
	move.b	ora2(a0),(a3)+
	move.b	ora2(a0),(a3)+
	move.b	ora2(a0),(a3)+
	rts
*
*	the ROM's FINDD2: CMD low, the reply must be D2; answer $55 (or 0
*	if it is not), CMD high, and wait for the drive to be ready.  Carry
*	set on an error, in D0.
*
findd2:	movem.l	d1-d4,-(a7)
	and.b	#$ef,orb2(a0)	* cmd=true
	move.b	#0,ddra2(a0)
	clr.l	d0
	bsr	wfbsy
	bne	fd8
	move.b	porta2(a0),d1	* the reply, without the strobe
	clr.b	d3
	cmp.b	d2,d1
	beq	fd5
	moveq	#$52,d0
	bra	fd6
fd5:	moveq	#$55,d3
fd6:	and.b	#$e7,orb2(a0)	* dir=out, cmd=true
	move.b	#$ff,ddra2(a0)
	move.b	d3,porta2(a0)
	or.b	#$10,orb2(a0)	* cmd=false
	tst.b	d0
	bne	fd8
	bsr	wfnbsy
fd8:	move.b	#0,ddra2(a0)
	or.b	#$18,orb2(a0)	* dir=in, cmd=false
	movem.l	(a7)+,d1-d4
	tst.b	d0
	beq	fd9
	ori	#1,ccr
	rts
fd9:	andi	#$fe,ccr
	rts
*
*	wait for busy, some 500ms: D0 $55 on a timeout, Z clear then
*
wfbsy:	move.w	#$ffff,d4
wb1:	btst	#BSY,orb2(a0)
	beq	wb9
	subq.w	#1,d4
	bne	wb1
	moveq	#$55,d0
wb9:	rts
*
*	wait for not busy: some 16 s, 10 ms (wfnbsy3), or D4 (wfnbsy1)
*
wfnbsy:	move.l	#$180000,d4
	bra	wfnbsy1
wfnbsy3: move.l	#$500,d4
wfnbsy1: btst	#BSY,orb2(a0)
	bne	wn9
	subq.l	#1,d4
	bne	wfnbsy1
	moveq	#$55,d0
wn9:	rts
*
*	reset the drive's controller, a tenth of a second each way
*
docres:	lea	via1,a3
	and.b	#$7f,orb1(a3)
	bsr	tenth
	or.b	#$80,orb1(a3)
tenth:	move.l	#$61a8,d1	* the ROM's DELAY_1
tn1:	subq.l	#1,d1
	bne	tn1
	rts
*
*	beep(): BEL, the boot menu's beep, through the ROM's TONE
*
	.globl	_beep
tone	.equ	$fe00b8
_beep:	movem.l	d1-d7/a0-a6,-(a7)
	move.l	#$20,d0		* pitch
	move.l	#250,d1		* 250 half milliseconds
	moveq	#4,d2		* volume
	jsr	tone
	movem.l	(a7)+,d1-d7/a0-a6
	rts
*
*	poweroff(): switch the Lisa off, as the ROM's PowerOff does after
*	the diskette is out: the floppy controller out of the shared memory
*	(DIE), the contrast off as its CONOFF, a second for it, and the COPS
*	command $21 (power off, timer off, clock on) through the ROM's
*	COPSCMD.  Returns if the Lisa is still on two seconds later.
*
	.globl	_poweroff
copscmd	.equ	$fe00a8
_poweroff: movem.l d1-d7/a0-a6,-(a7)
	lea	diskmem,a0
	bsr	chkfdir
	bcs	po1
	move.b	#$89,(a0)	* DIE, taken when the go byte is 0: not
	move.l	#$20000,d1	*   cmdchk, which waits for DSKDIAG, and the
po0:	tst.b	(a0)		*   6504 looping in its ROM gives none
	beq	po1
	subq.l	#1,d1
	bne	po0
po1:	moveq	#-1,d0		* the contrast off
	bsr	contrast
	move.l	#$40000,d1	* about a second
	bsr	tn1
	moveq	#$21,d0
	jsr	copscmd
	move.l	#$80000,d1	* about two
	bsr	tn1
	move.l	#$80,d0		* still on: the ROM's contrast back
	bsr	contrast
	movem.l	(a7)+,d1-d7/a0-a6
	rts
*
*	contrast: D0.B into the contrast latch, as the ROM's CONSET2: no stray
*	data to the latch with the drivers off, port A out, the value, and
*	the strobe, PB7.  The parallel port is left as it was.
*
contrast: lea	via2,a0
	move.b	ddrb2(a0),d2
	move.b	orb2(a0),d3
	move.b	ddra2(a0),d4
	move.b	#$84,ddrb2(a0)
	move.b	#4,orb2(a0)
	move.b	#$ff,ddra2(a0)
	move.b	d0,ora2(a0)
	bset	#7,orb2(a0)
	move.b	d4,ddra2(a0)
	move.b	d3,orb2(a0)
	move.b	d2,ddrb2(a0)
	rts
*
	.data
_cpmbase: .dc.l	cpm		* lowest address of CP/M
	.globl	_cpmend
_cpmend: .dc.l	0		* the end of its bss: tools/mklisa.py puts it
kqin:	.dc.w	0
kqout:	.dc.w	0
	.bss
kq:	.ds.b	KQSIZE
cmdbuf:	.ds.b	6		* the ProFile command
	.even
_prostat: .ds.b	4		* its status, after the last command
_protag: .ds.b	20		* the tag of the last block read
	.end
