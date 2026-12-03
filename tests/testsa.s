*	TESTS.68K start-up and glue (AS68)
	.text
	.globl	_main,_bdos,_bios,_ppost,_flushev,_getsr,_divz,_zhand,_zcount
	.globl	_tsuper,_zhandr
start:	move.l	4(a7),-(a7)	* the base page
	jsr	_main
	addq.l	#4,a7
	clr.l	d0		* BDOS 0
	trap	#2

*	bdos(func, param): longs
_bdos:	move.l	4(a7),d0
	move.l	8(a7),d1
	trap	#2
	rts

*	bios(func, d1, d2): longs
_bios:	move.l	4(a7),d0
	move.l	8(a7),d1
	move.l	12(a7),d2
	trap	#3
	rts

*	The Mac ROM traps want supervisor state, and a CP/M program runs in
*	user state.  super enters it with BDOS 62, which leaves the program
*	on the supervisor stack with its own in USP; user goes back, and A7
*	is the program's stack again.  Both are macros: a subroutine call
*	would push its return address on one stack and pop it from the
*	other.  The arguments are taken before, into the variables below.
*
*	ppost(what, message, modifiers): _PPostEvent, then set the
*	modifiers of the queue element it returns (evtQModifiers, 20)
_ppost:	move.l	4(a7),pwhat
	move.l	8(a7),pmsg
	move.l	12(a7),pmods
	moveq	#62,d0		* super
	trap	#2
	move.l	pwhat,a0
	move.l	pmsg,d0
	.dc.w	$a12f
	tst.w	d0
	bne	pp1
	move.l	pmods,d1
	move.w	d1,20(a0)
pp1:	ext.l	d0
	andi.w	#$dfff,sr	* user
	rts

*	flushev(mask): _FlushEvents
_flushev: move.l 4(a7),pmsg
	moveq	#62,d0		* super
	trap	#2
	move.l	pmsg,d0
	.dc.w	$a032
	andi.w	#$dfff,sr	* user
	rts

*	getsr(): the status register
_getsr:	move	sr,d0
	and.l	#$ffff,d0
	rts

*	tsuper(): BDOS 62, which returns on the supervisor stack; go on
*	on the stack we had (a warm boot resets the system's), and return
*	the status register
_tsuper: move.l	a7,a0
	moveq	#62,d0
	trap	#2
	move.l	a0,a7
	move	sr,d0
	and.l	#$ffff,d0
	rts

*	divz(): divide by zero, for the exception vector tests
_divz:	moveq	#0,d1
	moveq	#1,d0
	divu	d1,d0
	rts

*	zhand: a zero divide handler that counts, on the hardware vector
_zhand:	addq.l	#1,_zcount
	rte
*	zhandr: the same through the BDOS (BDOS 61), which wants RTR
_zhandr: addq.l	#1,_zcount
	rtr

	.data
_zcount: .dc.l	0
pwhat:	.dc.l	0
pmsg:	.dc.l	0
pmods:	.dc.l	0
	.end
