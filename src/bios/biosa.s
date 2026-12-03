*	biosa.s -- CP/M-68K BIOS for the Macintosh Plus: assembly part
*
*	The entry point the BDOS reaches through TRAP #3, the startup hook
*	_init that CPMLIB calls, and the glue to the Mac ROM traps.  Every
*	Mac trap stub saves all registers but D0 and A0, so that the Alcyon
*	C caller never sees them change.
*
	.text
	.globl	_init
	.globl	_wboot
	.globl	_ccp
	.globl	_cbios
	.globl	_biosinit
	.globl	_cpmbase
	.globl	cpm
	.globl	_key1tr
	.globl	_key2tr
*
trap3	.equ	$8c
*
*	_init: called by CPMLIB's entry point, before the CCP starts.
*	Returns the default drive/user in D0 (0 = A:, user 0): C: or the
*	first drive of the disk CP/M started from, when it was a SCSI disk.
*
	.globl	_bootdk
_init:	lea	entry,a0
	move.l	a0,trap3
	move.l	#_key1tr,$29e	* Key1Trans: the ROM keyboard driver
	move.l	#_key2tr,$2a2	* Key2Trans  posts no key events without
	move	#$2000,sr	* supervisor, all interrupts on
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
*	Mac ROM traps.  C calls them as f(pb) or f(mask, rec), all
*	arguments long.  They return the Mac result code, sign extended.
*
	.globl	_macread
	.globl	_macwrit
	.globl	_macctl
	.globl	_macstat
	.globl	_osevent
	.globl	_osavail
	.globl	_flushev
	.globl	_initevs
	.globl	_sysbeep
*
_macread: move.l 4(a7),a0
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a002		* _Read
	bra	trapret
*
_macwrit: move.l 4(a7),a0
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a003		* _Write
	bra	trapret
*
_macctl: move.l	4(a7),a0
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a004		* _Control
	bra	trapret
*
_macstat: move.l 4(a7),a0
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a005		* _Status
	bra	trapret
*
_osevent: move.l 4(a7),d0	* event mask
	move.l	8(a7),a0	* event record
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a031		* _GetOSEvent
	bra	trapret
*
_osavail: move.l 4(a7),d0
	move.l	8(a7),a0
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a030		* _OSEventAvail
	bra	trapret
*
_initevs: move.l 4(a7),d0	* number of event queue elements
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a06d		* _InitEvents: the ROM does it only after
	bra	trapret		* the boot blocks return, and ours never do
*
_sysbeep: movem.l d1-d7/a1-a6,-(a7)	* sysbeep(): BEL
	move.w	#10,-(a7)	* duration, in ticks
	.dc.w	$a9c8		* _SysBeep, a Toolbox trap: Pascal call
	clr.l	d0
	bra	trapret
*
_flushev: move.l 4(a7),d0	* stop mask << 16 | event mask
	movem.l	d1-d7/a1-a6,-(a7)
	.dc.w	$a032		* _FlushEvents
*
trapret: movem.l (a7)+,d1-d7/a1-a6
	ext.l	d0
	rts
*
*	scsiio(id, cdb, len, tib, wr): one SCSI command to target id,
*	through the ROM SCSI Manager (_SCSIDispatch, Pascal calls): the
*	command block cdb of len bytes, then, if tib is not 0, the data
*	through that transfer instruction block, written if wr, else read.
*	Returns 0 when it went well, -1 when nothing answers at that id,
*	and 1 for any other failure.  All arguments long.
*
	.globl	_scsiio
_scsiio: movem.l d1-d7/a1-a6,-(a7)
	lea	56(a7),a2	* the arguments, past 13 registers and the return
	clr.w	-(a7)
	move.w	#1,-(a7)	* SCSIGet: the bus
	.dc.w	$a815
	move.w	(a7)+,d3
	bne	sc8
	clr.w	-(a7)
	move.w	2(a2),-(a7)	* id
	move.w	#2,-(a7)	* SCSISelect
	.dc.w	$a815
	move.w	(a7)+,d3
	bne	sc7		* nobody there; the bus is free again
	clr.w	-(a7)
	move.l	4(a2),-(a7)	* cdb
	move.w	10(a2),-(a7)	* len
	move.w	#3,-(a7)	* SCSICmd
	.dc.w	$a815
	move.w	(a7)+,d3
	bne	sc5
	move.l	12(a2),d0	* tib
	beq	sc5
	clr.w	-(a7)
	move.l	d0,-(a7)
	moveq	#5,d0		* SCSIRead
	tst.l	16(a2)
	beq	sc4
	moveq	#6,d0		* SCSIWrite
sc4:	move.w	d0,-(a7)
	.dc.w	$a815
	move.w	(a7)+,d3
sc5:	clr.w	-(a7)		* SCSIComplete, always after a select
	pea	scstat
	pea	scmsg
	move.l	#300,-(a7)	* ticks to wait, 5 seconds
	move.w	#4,-(a7)
	.dc.w	$a815
	move.w	(a7)+,d0
	or.w	d0,d3
	move.w	scstat,d0
	and.w	#$3e,d0		* the status byte: 0 good
	or.w	d0,d3
	beq	sc9
sc8:	moveq	#1,d3
	bra	sc9
sc7:	moveq	#-1,d3
sc9:	move.w	d3,d0
	ext.l	d0
	movem.l	(a7)+,d1-d7/a1-a6
	rts
*
*	The serial ports, driven on the SCC directly with polling: the ROM
*	serial drivers live in a resource CP/M has no Resource Manager for.
*	port is the offset of the control register: 0 printer port
*	(channel B), 2 modem port (channel A); data is 4 further on.  The
*	registers the ROM set up for the mouse interrupts (1, 9, 15) are
*	left alone.  The SCC wants some time between two accesses.
*
	.globl	_sccinit
	.globl	_sccout
	.globl	_sccost
	.globl	_sccin
	.globl	_sccist
*
sccrd	.equ	$9ffff8		* read base
sccwr	.equ	$bffff9		* write base
*
*	sccinit(port): 9600 baud, 8 data bits, no parity, 1 stop bit
*
_sccinit: move.l 4(a7),d0
	lea	sccwr,a0
	lea	scctab,a1
	move	sr,-(a7)
	or	#$0700,sr	* the pointer is shared with the mouse handler
si1:	move.b	(a1)+,d1	* register
	bmi	si2
	move.b	d1,0(a0,d0.w)
	nop
	nop
	nop
	nop
	move.b	(a1)+,0(a0,d0.w) * value
	nop
	nop
	nop
	nop
	bra	si1
si2:	move	(a7)+,sr
	rts
*
*	sccout(port, c, hsk): wait for the transmit buffer, and with hsk
*	for the handshake input (CTS, high = hold back), then send c
*
_sccout: move.l	4(a7),d0
	lea	sccrd,a1
so1:	move.b	0(a1,d0.w),d1	* RR0
	btst	#2,d1		* transmit buffer empty
	beq	so1
	tst.l	12(a7)
	beq	so2
	btst	#5,d1		* CTS
	bne	so1
so2:	lea	sccwr,a0
	move.b	11(a7),4(a0,d0.w)
	rts
*
*	sccost(port, hsk): -1 if sccout would not wait, else 0
*
_sccost: move.l	4(a7),d0
	lea	sccrd,a1
	move.b	0(a1,d0.w),d1
	clr.l	d0
	btst	#2,d1
	beq	sos1
	tst.l	8(a7)
	beq	sos2
	btst	#5,d1
	bne	sos1
sos2:	moveq	#-1,d0
sos1:	rts
*
*	sccist(port): -1 if a character has come in, else 0
*
_sccist: move.l	4(a7),d0
	lea	sccrd,a1
	move.b	0(a1,d0.w),d1
	clr.l	d0
	btst	#0,d1		* receive character available
	beq	sis1
	moveq	#-1,d0
sis1:	rts
*
*	sccin(port): wait for a character and return it
*
_sccin:	move.l	4(a7),d1
	lea	sccrd,a1
sn1:	btst	#0,0(a1,d1.w)
	beq	sn1
	clr.l	d0
	move.b	4(a1,d1.w),d0
	rts
*
	.data
_cpmbase: .dc.l	cpm		* lowest address of CP/M
scstat:	.dc.w	0		* SCSIComplete's status
scmsg:	.dc.w	0		* and message
*
*	register, value pairs for sccinit, ended by -1; the registers 8 to
*	15 are reached by the Point High command in the same write
scctab:	.dc.b	4,$44		* x16 clock, 1 stop bit, no parity
	.dc.b	3,$c0		* receive 8 bits, receiver off
	.dc.b	5,$e2		* DTR, transmit 8 bits, RTS, transmitter off
	.dc.b	11,$50		* receive and transmit clocks: the generator
	.dc.b	12,10		* time constant: 3.672 MHz / 32 / (10 + 2)
	.dc.b	13,0		*   = 9562 baud
	.dc.b	14,$01		* generator on, from the RTxC clock
	.dc.b	3,$c1		* receiver on
	.dc.b	5,$ea		* transmitter on
	.dc.b	-1
	.even
	.end
